from citation_service import WorkOrderNote, dedupe_citations


def test_dedupe_keeps_distinct_sources_and_latest_follow_up():
    notes = [
        WorkOrderNote("WO-7", "photo-a", "dispatched", "inspect valve", "https://research.test/a", "A"),
        WorkOrderNote("WO-7", "photo-a", "complete", "replace valve", "https://research.test/a", "A"),
        WorkOrderNote("WO-8", "photo-b", "queued", "confirm access", "https://research.test/b", "B"),
    ]
    result = dedupe_citations(notes)
    assert [note.source_url for note in result] == ["https://research.test/a", "https://research.test/b"]
    assert result[0].technician_follow_up == "replace valve"


def test_workflow_uses_documented_vector_fields_and_openai_embeddings(monkeypatch):
    import io
    import json
    import citation_service as service

    calls = []
    responses = [
        {"ok": True, "data": {}},
        {"ok": True, "data": {}},
        {"ok": True, "data": {"results": [{"url": "https://research.test/a"}]}},
        {"ok": True, "data": {"content": "Inspect valve"}},
        {"object": "list", "data": [{"embedding": [0.1, 0.2]}]},
        {"ok": True, "data": {}},
        {"ok": True, "data": {}},
    ]

    def respond(request, timeout):
        calls.append((request.full_url, json.loads(request.data)))
        response = io.BytesIO(json.dumps(responses.pop(0)).encode())
        response.status = 200
        return response

    monkeypatch.setattr(service, "urlopen", respond)
    result = service.collect_research(service.InfraiClient("test"), "query", "bucket", "collection")
    assert result["citation_count"] == 1
    assert calls[1][1] == {"collection": "collection", "dimension": 1536, "metric": "cosine"}
    vector = calls[5][1]["vectors"][0]
    assert vector["embedding"] == [0.1, 0.2]
    assert "values" not in vector
