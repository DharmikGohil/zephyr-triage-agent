# Architecture

## Layers

Dependencies point inwards only. `import-linter` checks this in CI.

```
triage-backend/
├── src/
│   ├── bootstrap/        settings, wiring, entry points (API, MCP server, command line)
│   ├── presentation/     api/ (FastAPI), mcp/ (tool server), web/ (demo page), cli/
│   ├── infrastructure/   everything that touches a library or the outside world
│   │   ├── workflow/     the LangGraph graph and its saved state
│   │   ├── search/       chunking, BM25, embeddings, Chroma, rank fusion
│   │   ├── ontology/     SPARQL queries
│   │   ├── services/     tools/ (MCP client, retries), github/, llm/
│   │   ├── repository/   reads the data files
│   │   └── registry.py   builds each of these once
│   └── domain/           no frameworks
│       ├── entities/  errors/  interfaces/  prompts/
│       ├── services/     area ranking, duplicate rule, citation check, reply template
│       └── use_cases/    triage/ and evaluation/
├── data/                 corpus/, golden/ (dev and test), ontology/
├── scripts/              build the data, tune, compare retrieval, evaluate
└── tests/                MCP, workflow, API and evaluation-data tests
```

Unit tests sit beside the code in `__tests__/`.

## One issue, step by step

| Step | What happens | Where |
|---|---|---|
| gather | Three tools are called at once over MCP | `gather_evidence_usecase.py` |
| classify | Areas are ranked from evidence; Claude may reorder the top ten | `area_ranker.py`, `classify_issue_usecase.py` |
| check_duplicate | The closest past issue is flagged at 0.6 word overlap or more | `duplicate_policy.py` |
| draft | Claude or the template writes; the citation check decides which is used | `draft_reply_usecase.py` |
| review | `interrupt()` saves the run and waits for approve, edit or reject | `langgraph_triage_workflow.py` |

Graph nodes hold no rules. Each calls one use case, so the rules can be tested without LangGraph.

## Two ways to run

- **One process**: with `MCP_URL` empty, the agent talks MCP to a server object in memory.
- **Two processes**: with `MCP_URL` set, it uses Streamable HTTP with a bearer token.

The agent's code is the same in both.
