# NCBI BioIntelligence

An integrated, web-based bioinformatics workbench for searching NCBI records, analyzing biological sequences, and exploring genomic data.

## Current capabilities

- Search NCBI Entrez databases (nucleotide, protein, gene, and genome).
- Retrieve NCBI records by accession or Entrez ID through the API.
- Analyze DNA and RNA composition, GC content, sequence length, and candidate open reading frames.
- Analyze protein composition and estimated molecular properties.
- Upload FASTA and GenBank files for local analysis.
- Compare two sequences using Biopython global pairwise alignment.
- Responsive dashboard with guided entry points for the existing workflows.

## Dashboard and roadmap

The dashboard groups the workbench into these areas:

- **Sequence intelligence:** sequence statistics, motifs and richer alignment views (motif search and expanded visualization are planned).
- **Genome explorer:** annotated feature maps, coordinate/strand inspection, and circular-genome support (planned).
- **Molecular structure explorer:** sourced DNA/RNA/protein structures, sequence-to-residue mapping, and clear archive-versus-prediction provenance (planned; not enabled on main yet).
- **Variant comparison:** substitutions, insertions and deletions between supplied sequences (planned; current comparison returns alignment data).
- **NCBI relationships:** navigable gene, nucleotide, protein and publication links with provenance (planned).
- **Reports and reproducibility:** exportable results with accession, source, retrieval date, software version and analysis parameters (planned).
- **Guided workflows:** integrated task paths across search, upload, analysis, comparison and reporting (being developed).

Dashboard preview cards marked **PLANNED** are roadmap concepts, not implemented functionality. The dashboard does not display fabricated usage statistics or pretend these modules are live.

> Research-support software, not a clinical diagnostic system. Results are not medical advice or experimentally validated conclusions. Distinguish retrieved annotations, computed results, and predictions.

## Quick start

Python 3.10 or newer is recommended.

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
uvicorn backend.app:app --reload
```

Open http://127.0.0.1:8000. Alternatively, run `python main.py`.

## NCBI configuration

Set `NCBI_EMAIL` to a monitored contact email before sustained requests. Optional `NCBI_API_KEY` can be supplied as an environment variable. Do not commit secrets.

## Supported inputs

- FASTA: `.fa`, `.fasta`, `.fna`, `.ffn`, `.faa`, `.frn`
- GenBank: `.gb`, `.gbk`, `.genbank`

Large genome files require streaming/chunked processing in a later milestone; the initial upload endpoint applies a configurable size limit.

## Scientific provenance

Keep accession identifiers, source database, retrieval date, software version, and analysis parameters with exported results. Clearly label source annotations, computed values, and predictions.
