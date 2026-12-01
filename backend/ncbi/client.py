"""Asynchronous NCBI E-utilities client. See https://www.ncbi.nlm.nih.gov/books/NBK25501/."""
from typing import Any
import json
import httpx
from backend.config import settings

class NCBIError(RuntimeError):
    pass

class NCBIClient:
    def __init__(self) -> None:
        self.base_url = settings.ncbi_base_url.rstrip("/")
        self.timeout = settings.request_timeout_seconds

    def _common_params(self) -> dict[str, str]:
        params = {"tool": settings.ncbi_tool}
        if settings.ncbi_email:
            params["email"] = settings.ncbi_email
        if settings.ncbi_api_key:
            params["api_key"] = settings.ncbi_api_key
        return params

    async def _get(self, endpoint: str, params: dict[str, Any]) -> str:
        query = {**self._common_params(), **params}
        try:
            async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True) as client:
                response = await client.get(f"{self.base_url}/{endpoint}.fcgi", params=query)
                response.raise_for_status()
                return response.text
        except httpx.HTTPError as exc:
            raise NCBIError(f"NCBI request failed: {exc}") from exc

    async def search(self, database: str, term: str, limit: int = 10) -> dict[str, Any]:
        text = await self._get("esearch", {"db": database, "term": term, "retmax": limit, "retmode": "json"})
        try:
            data = json.loads(text)["esearchresult"]
            return {"database": database, "query": term, "count": int(data.get("count", 0)), "ids": data.get("idlist", []), "translation": data.get("querytranslation", "")}
        except (ValueError, KeyError, TypeError) as exc:
            raise NCBIError("NCBI returned an unexpected search response.") from exc

    async def fetch(self, database: str, identifier: str, rettype: str = "fasta") -> str:
        return await self._get("efetch", {"db": database, "id": identifier, "rettype": rettype, "retmode": "text"})

    async def linked_records(self, database: str, uid: str) -> dict[str, Any]:
        """Return NCBI ELink relationships for one Entrez UID."""
        allowed = {"gene", "nuccore", "protein"}
        if database not in allowed:
            raise ValueError("Relationships are supported for gene, nucleotide and protein records.")
        text = await self._get("elink", {
            "dbfrom": database,
            "db": "nuccore,protein,gene,pubmed",
            "id": uid,
            "retmode": "json",
        })
        try:
            payload = json.loads(text)
            linksets = payload.get("linksets", [])
            output: dict[str, list[str]] = {}
            for linkset in linksets:
                for group in linkset.get("linksetdbs", []) or []:
                    target = group.get("dbto")
                    ids = [str(item) for item in group.get("links", [])]
                    if target and ids:
                        output.setdefault(target, []).extend(ids)
            return {"source_database": database, "source_uid": str(uid), "links": output,
                    "evidence_source": "NCBI Entrez ELink"}
        except (ValueError, TypeError, AttributeError) as exc:
            raise NCBIError("NCBI returned an unexpected relationship response.") from exc

ncbi_client = NCBIClient()
