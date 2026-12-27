# API and tools

Requests need `Authorization: Bearer <API_TOKEN>` when `API_TOKEN` is set. Interactive docs are at `/docs`.

| Request | Body | Returns |
|---|---|---|
| `POST /triages` | `{"title", "body"}` or `{"issue_number"}` | 201 with the run, awaiting review |
| `POST /triages/live` | the same | One JSON object per line: each step as it ends, then the run |
| `GET /triages/{id}` | | The run |
| `POST /triages/{id}/review` | `{"action": "approve" \| "edit" \| "reject", "reviewer", "edited_body"?, "corrected_area"?}` | The finished run |
| `GET /health` | | `{"status": "ok"}`, no token needed |

Errors look like `{"error": {"code", "message"}}`.

| Status | Code | Meaning |
|---|---|---|
| 404 | `TRIAGE_NOT_FOUND` | No run has this id |
| 409 | `INVALID_REVIEW` | Already reviewed, or an edit without text |
| 422 | `TOOL_REJECTED` | A tool refused, for example an unknown issue number |
| 503 | `TOOL_UNAVAILABLE` | A tool was still failing after its retries |

## MCP tools

All are read-only. A failure is JSON: `{"code", "message", "retryable", "retry_after"}`.

| Tool | Input | Returns |
|---|---|---|
| `search_issues` | `query`, `limit` | Fixed issues with areas and fix commits |
| `search_docs` | `query`, `limit` | Documentation passages with links |
| `lookup_hardware` | `text` | Boards, chips and drivers named in the text |
| `get_issue` | `number` | One live issue from GitHub |
