# NCBI BioIntelligence

An integrated, web-based bioinformatics workbench for searching NCBI records, analyzing biological sequences, and exploring genomic data.

## Current capabilities

- Search NCBI Entrez databases (nucleotide, protein, gene, and genome).
- Retrieve NCBI records by accession or Entrez ID through the API.
- Analyze DNA and RNA composition, GC content, sequence length, and candidate open reading frames.
- Analyze protein composition and estimated molecular properties.
- Upload FASTA and GenBank files for local analysis.
- Compare two sequences using Biopython global pairwise alignment.
- Interactive genome feature map and annotation table from NCBI GenBank records.\n- RCSB PDB metadata lookup, embedded interactive 3D viewer, and mmCIF coordinate links.\n- NCBI ESearch + ELink record relationship explorer for gene, nucleotide and protein records.\n- Session-aware JSON/CSV reports that collect source records and completed analyses.\n- Responsive dashboard with guided entry points for the existing workflows.

## Implemented research workflows\n\n- **Genome feature explorer:** loads GenBank annotations by accession and renders a coordinate-scaled feature map plus a feature table. Features are source annotations, not predictions.\n- **3D structure explorer:** retrieves RCSB PDB entry metadata and embeds the RCSB interactive viewer; provides the archive record and mmCIF coordinate download. It does not fabricate structures when an entry is unavailable.\n- **NCBI record relationships:** resolves Entrez UIDs with ESearch and retrieves linked database IDs with ELink. Link availability depends on the source record.\n- **Reports:** exports session-captured source records, analyses and methods to JSON or CSV.\n\n## Dashboard and roadmap

The dashboard groups the workbench into these areas:

- **Sequence intelligence:** sequence statistics, motifs and richer alignment views (motif search and expanded visualization are planned).
- **Genome explorer:** annotated linear feature maps and coordinate/strand inspection are implemented; circular rendering and zoomable multi-scale tracks remain future enhancements.
- **Molecular structure explorer:** archived PDB metadata and interactive RCSB viewer are implemented; sequence-to-residue mapping and predicted-model integrations remain future enhancements.
- **Variant comparison:** substitutions, insertions and deletions between supplied sequences (planned; current comparison returns alignment data).
- **NCBI relationships:** NCBI ESearch/ELink retrieval of linked gene, nucleotide, protein and publication IDs is implemented; richer cross-record summaries remain future enhancements.
- **Reports and reproducibility:** session-aware JSON/CSV exports with source records, completed analyses and methods are implemented; PDF/HTML formatting and richer software-environment manifests remain future enhancements.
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
