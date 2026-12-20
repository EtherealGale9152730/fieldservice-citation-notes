"""Collect field-service research citations and retain the latest follow-up."""

from __future__ import annotations

import base64
import json
import os
import time
from dataclasses import dataclass, asdict
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.status = status


class InfraiClient:
    def __init__(self, key: str, base_url: str = "https://api.infrai.cc") -> None:
        self.key = key
        self.base_url = base_url.rstrip("/")

    def request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = None if body is None else json.dumps(body).encode("utf-8")
        request = Request(
            self.base_url + path,
            data=payload,
            method=method,
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
        )
        for attempt in range(4):
            try:
                with urlopen(request, timeout=30) as response:
                    status = response.status
                    raw = response.read().decode("utf-8")
                    retry_after = None
            except HTTPError as error:
                status = error.code
                raw = error.read().decode("utf-8")
                retry_after = error.headers.get("Retry-After")
            except URLError as error:
                if attempt == 3:
                    raise RuntimeError(f"transport error: {error.reason}") from error
                time.sleep(2**attempt)
                continue
            envelope = json.loads(raw)
            if not (200 <= status < 300 and path == "/v1/embeddings") and envelope.get("ok") is not True:
                detail = envelope.get("error", {})
                code = detail.get("code", "INFRAI_ERROR") if isinstance(detail, dict) else "INFRAI_ERROR"
                if status == 429 and attempt < 3:
                    delay = float(retry_after) if retry_after else 2**attempt
                    time.sleep(delay)
                    continue
                raise InfraiError(code, detail, status)
            return envelope
        raise RuntimeError("request retry limit reached")


@dataclass(frozen=True)
class WorkOrderNote:
    work_order_id: str
    photo_url: str
    dispatch_status: str
    technician_follow_up: str
    source_url: str
    source_title: str


def dedupe_citations(notes: list[WorkOrderNote]) -> list[WorkOrderNote]:
    """Keep one citation per source and prefer the latest note for each work order."""
    by_source: dict[str, WorkOrderNote] = {}
    for note in notes:
        previous = by_source.get(note.source_url)
        if previous is None or note.technician_follow_up != previous.technician_follow_up:
            by_source[note.source_url] = note
    return list(by_source.values())


def collect_research(client: InfraiClient, query: str, bucket: str, collection: str) -> dict[str, Any]:
    """Search sources, preserve citations, and return the field-service record."""
    client.request("POST", "/v1/storage/bucket/create", {"name": bucket})
    client.request("POST", "/v1/vector/collection/create", {"collection": collection, "dimension": 1536, "metric": "cosine"})
    search = client.request("POST", "/v1/web/search", {"query": query, "max_results": 5, "include_domains": [], "exclude_domains": []})
    notes: list[WorkOrderNote] = []
    for result in search["data"].get("results", []):
        url = result["url"]
        scraped = client.request("POST", "/v1/web/scrape", {"url": url, "format": "text"})
        content = scraped["data"].get("content", "")
        notes.append(WorkOrderNote("WO-RESEARCH", "", "research", content[:160], url, result.get("title", url)))
    unique = dedupe_citations(notes)
    for note in unique:
        embedding = client.request("POST", "/v1/embeddings", {"input": note.technician_follow_up, "model": "text-embedding-3-small"})
        vector = embedding["data"][0]["embedding"]
        client.request("POST", "/v1/vector/upsert", {"collection": collection, "vectors": [{"id": note.source_url, "embedding": vector, "metadata": asdict(note)}]})
    archive = json.dumps([asdict(note) for note in unique]).encode("utf-8")
    client.request("PUT", f"/v1/storage/object/put/{bucket}/citation-notes.json", {"data_base64": base64.b64encode(archive).decode("ascii"), "content_type": "application/json"})
    return {"query": query, "citation_count": len(unique), "citations": [asdict(note) for note in unique]}


def main() -> None:
    key = os.environ["INFRAI_API_KEY"]
    result = collect_research(InfraiClient(key), "field service citation collector", "fieldservice-research", "fieldservice-citations")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
