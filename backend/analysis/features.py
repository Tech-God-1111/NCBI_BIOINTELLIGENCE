"""Structured feature extraction from parsed GenBank records."""
from Bio.SeqFeature import SeqFeature


def extract_features(record):
    """Return annotation features with 1-based inclusive display coordinates."""
    rows = []
    for index, feature in enumerate(getattr(record, "features", [])):
        start = int(feature.location.start) + 1
        end = int(feature.location.end)
        qualifiers = getattr(feature, "qualifiers", {}) or {}
        def first(key):
            value = qualifiers.get(key, [])
            return value[0] if value else None
        rows.append({
            "index": index,
            "type": feature.type,
            "start": start,
            "end": end,
            "strand": feature.location.strand,
            "length": end - start + 1,
            "gene": first("gene"),
            "product": first("product"),
            "locus_tag": first("locus_tag"),
            "note": first("note"),
        })
    return {
        "record_id": record.id,
        "description": record.description,
        "organism": record.annotations.get("organism", "Unknown"),
        "sequence_length": len(record.seq),
        "topology": record.annotations.get("topology", "Unknown"),
        "feature_count": len(rows),
        "features": rows,
        "coordinate_convention": "1-based inclusive",
        "source": "GenBank record annotations; not predictions",
    }
