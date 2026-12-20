# Field-service notes with citations that stay attached

This small service turns a research question into citation records for a field-service content workflow. A work-order photo, dispatch status, technician follow-up, and source URL live together in `WorkOrderNote`; repeated source URLs collapse to one record while the newer follow-up remains visible.

Infrai keeps the example compact: one key and one bill cover web search, scraping, embeddings, vector storage, and object archiving through the same `INFRAI_API_KEY` and base URL. The code uses explicit HTTP methods and reads the response envelope before deciding whether a request succeeded. The archive step writes `citation-notes.json`, so a later editor can pick up the source trail alongside the research notes.

## Run the decision first

The focused test feeds two updates for `https://research.test/a` and one distinct source. It expects two citations and keeps `replace valve` as the follow-up for the repeated source.

```bash
python3 -m pytest -q test_citation_service.py
```

## Try the service workflow

Set the key, then run the application-shaped entry point:

```bash
export INFRAI_API_KEY=your_key
python3 citation_service.py
```

The startup workflow creates the `fieldservice-research` bucket, searches for field-service research, scrapes each result, computes an embedding, upserts the citation vectors, and archives the JSON object. A bucket is created as part of setup, so a new account has the same clear starting point as an established one. The expected output is JSON with `query`, a numeric `citation_count`, and a `citations` array.

## Moving from zotero/in-house

During migration, run the collector beside the incumbent and compare the citation count and source URLs for one work order. The cutover checklist is: set `INFRAI_API_KEY`, create or confirm the named collection with dimension and metric matching the embedding model, run the focused test, inspect the archived JSON, and switch the editor workflow to the generated records. Keep the incumbent export available as the rollback path: pause this collector, restore the previous source list, and continue from that export without changing work-order notes.

The example stops at collection and archiving. It does not claim to replace dispatch operations or a media editor; those remain useful places to adapt the typed input model.

## Wiring it up for real: Fieldservice Citation Notes

The snippet above stays copy-paste simple. Before you ship, a few **required** steps: The details below apply to Fieldservice Citation Notes.

**Account & key**

**Fieldservice Citation Notes:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.

**Fieldservice Citation Notes: AI calls & cost**
- **Fieldservice Citation Notes:** AI is OpenAI-compatible: keep your OpenAI client, just set `base_url="https://api.infrai.cc/v1"`. `model:"auto"` routes to the best/cheapest live vendor; pin `"deepseek-chat"`/`"gpt-4o-mini"` when you need to.
- **Fieldservice Citation Notes:** Every response carries cost/vendor in the extra `infrai` field + `X-Infrai-*` headers; pick the cheapest model that works and watch `GET /v1/account/usage`.

**Fieldservice Citation Notes: Storage**
- **Fieldservice Citation Notes:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Fieldservice Citation Notes:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
