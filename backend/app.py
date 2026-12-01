"""FastAPI application for NCBI BioIntelligence."""
from pathlib import Path
from io import StringIO
import csv
import json
from datetime import datetime, timezone
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from Bio import SeqIO
from Bio.Align import PairwiseAligner
from backend.analysis.common import validate_sequence
from backend.analysis.dna import analyze_dna
from backend.analysis.rna import analyze_rna
from backend.analysis.protein import analyze_protein
from backend.analysis.genome import summarize_genbank_record
from backend.analysis.features import extract_features
from backend.config import settings
from backend.models import SequenceRequest, CompareRequest, NCBISearchRequest
from backend.ncbi.client import ncbi_client, NCBIError
from backend.services.file_parser import parse_records

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
app = FastAPI(title=settings.app_name, version="0.1.0", description="Research-support bioinformatics workstation.")
app.mount("/static", StaticFiles(directory=FRONTEND / "static"), name="static")

@app.get("/", include_in_schema=False)
async def dashboard():
    return FileResponse(FRONTEND / "index.html")

@app.get("/api/health")
async def health():
    return {"status": "ok", "application": settings.app_name, "version": app.version}

@app.post("/api/ncbi/search")
async def ncbi_search(request: NCBISearchRequest):
    try:
        return await ncbi_client.search(request.database, request.term, request.limit)
    except NCBIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

@app.get("/api/ncbi/fetch")
async def ncbi_fetch(database: str = Query("nuccore"), identifier: str = Query(..., min_length=1), rettype: str = Query("fasta")):
    if database not in {"nuccore", "protein", "gene", "genome"}:
        raise HTTPException(status_code=400, detail="Unsupported NCBI database.")
    if rettype not in {"fasta", "gb", "gbwithparts", "xml"}:
        raise HTTPException(status_code=400, detail="Unsupported record format.")
    try:
        return {"database": database, "identifier": identifier, "record": await ncbi_client.fetch(database, identifier, rettype)}
    except NCBIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

@app.get("/api/genome/features")
async def genome_features(accession: str = Query(..., min_length=1, max_length=100)):
    """Fetch a GenBank record and return its source-annotated features."""
    try:
        raw = await ncbi_client.fetch("nuccore", accession, "gb")
        record = SeqIO.read(StringIO(raw), "genbank")
        result = extract_features(record)
        result["provenance"] = {"database": "NCBI nuccore", "accession_requested": accession,
                                "retrieved_at_utc": datetime.now(timezone.utc).isoformat()}
        return result
    except NCBIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except (ValueError, OSError) as exc:
        raise HTTPException(status_code=422, detail="Could not parse a single GenBank record for that accession.") from exc

class ReportRequest(BaseModel):
    title: str = Field(default="BioIntelligence analysis", max_length=200)
    source_records: list[dict] = Field(default_factory=list, max_length=100)
    analyses: list[dict] = Field(default_factory=list, max_length=100)
    methods: list[str] = Field(default_factory=list, max_length=100)
    format: str = Field(default="json", pattern="^(json|csv)$")

@app.post("/api/reports/export")
async def export_report(request: ReportRequest):
    """Export submitted results with generation time and explicit provenance fields."""
    report = {"title": request.title, "generated_at_utc": datetime.now(timezone.utc).isoformat(),
              "source_records": request.source_records, "analyses": request.analyses,
              "methods": request.methods,
              "notice": "Research aid; validate biological conclusions independently."}
    if request.format == "json":
        return Response(json.dumps(report, indent=2), media_type="application/json",
                        headers={"Content-Disposition": 'attachment; filename="biointelligence-report.json"'})
    stream = StringIO()
    writer = csv.DictWriter(stream, fieldnames=["section", "index", "data"])
    writer.writeheader()
    for section in ("source_records", "analyses", "methods"):
        for index, item in enumerate(report[section]):
            writer.writerow({"section": section, "index": index, "data": json.dumps(item, ensure_ascii=False)})
    return Response(stream.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="biointelligence-report.csv"'})

@app.post("/api/analyze/sequence")
async def analyze_sequence(request: SequenceRequest):
    try:
        sequence, molecule = validate_sequence(request.sequence, request.molecule)
        result = analyze_dna(sequence) if molecule == "dna" else analyze_rna(sequence) if molecule == "rna" else analyze_protein(sequence)
        result.update({"sequence_id": request.sequence_id, "analysis_type": "computed"})
        return result
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post("/api/analyze/compare")
async def compare_sequences(request: CompareRequest):
    try:
        a, kind_a = validate_sequence(request.sequence_a, request.molecule)
        b, kind_b = validate_sequence(request.sequence_b, request.molecule)
        if kind_a != kind_b:
            raise ValueError("Both sequences must be the same molecule type.")
        aligner = PairwiseAligner()
        aligner.mode = "global"
        alignment = aligner.align(a, b)[0]
        return {"molecule": kind_a.upper(), "length_a": len(a), "length_b": len(b), "alignment_score": float(alignment.score), "aligned_blocks_a": alignment.aligned[0].tolist(), "aligned_blocks_b": alignment.aligned[1].tolist(), "method": "Biopython PairwiseAligner global alignment", "note": "Inspect the alignment for rigorous gap-aware identity calculations."}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post("/api/files/analyze")
async def analyze_file(file: UploadFile = File(...)):
    content = await file.read()
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds the {settings.max_upload_mb} MB upload limit.")
    try:
        fmt, records = parse_records(file.filename or "upload.fa", content)
        output = []
        for record in records:
            if fmt == "genbank":
                summary = summarize_genbank_record(record)
            else:
                seq, kind = validate_sequence(str(record.seq), "auto")
                summary = analyze_dna(seq) if kind == "dna" else analyze_rna(seq) if kind == "rna" else analyze_protein(seq)
                summary.update({"record_id": record.id, "description": record.description})
            output.append(summary)
        return {"filename": file.filename, "format": fmt, "record_count": len(output), "records": output}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.get("/api")
async def api_root():
    return {"message": "NCBI BioIntelligence API", "docs": "/docs", "health": "/api/health"}
