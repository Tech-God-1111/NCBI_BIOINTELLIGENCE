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


@app.get("/api/structures/{pdb_id}")
async def structure_metadata(pdb_id: str):
    """Return archive metadata and a viewer URL for an existing RCSB PDB entry."""
    import re
    import httpx
    entry = pdb_id.strip().upper()
    if not re.fullmatch(r"[0-9][A-Z0-9]{3}", entry):
        raise HTTPException(status_code=422, detail="Enter a valid four-character PDB ID, such as 1CRN.")
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
            response = await client.get(f"https://data.rcsb.org/rest/v1/core/entry/{entry}")
            if response.status_code == 404:
                raise HTTPException(status_code=404, detail="PDB entry was not found in RCSB.")
            response.raise_for_status()
            data = response.json()
        return {
            "pdb_id": entry,
            "title": data.get("struct", {}).get("title", "Untitled structure"),
            "experimental_method": data.get("exptl", [{}])[0].get("method") if data.get("exptl") else None,
            "resolution_angstrom": (data.get("rcsb_entry_info") or {}).get("resolution_combined"),
            "source": "RCSB Protein Data Bank archive",
            "metadata_url": f"https://www.rcsb.org/structure/{entry}",
            "viewer_url": f"https://www.rcsb.org/3d-view/{entry}",
            "coordinates_source": f"https://files.rcsb.org/download/{entry}.cif",
            "notice": "Archive structure; coordinates and biological assembly interpretation are supplied by RCSB.",
        }
    except HTTPException:
        raise
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="RCSB structure service is unavailable.") from exc

@app.get("/api")
async def api_root():
    return {"message": "NCBI BioIntelligence API", "docs": "/docs", "health": "/api/health"}


@app.get("/api/ncbi/relationships")
async def ncbi_relationships(
    database: str = Query("gene", pattern="^(gene|nuccore|protein)$"),
    identifier: str = Query(..., min_length=1, max_length=120),
):
    """Resolve a user query to NCBI UIDs, then retrieve source-linked records via ELink."""
    try:
        search = await ncbi_client.search(database, identifier, limit=5)
        records = []
        for uid in search.get("ids", []):
            links = await ncbi_client.linked_records(database, str(uid))
            records.append({"uid": str(uid), "links": links["links"],
                            "evidence_source": links["evidence_source"]})
        return {"database": database, "query": identifier, "match_count": search.get("count", 0),
                "records": records, "link_databases": ["gene", "nuccore", "protein", "pubmed"],
                "notice": "Links are returned by NCBI Entrez; link availability varies by record and database."}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except NCBIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
