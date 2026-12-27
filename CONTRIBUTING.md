# Contributing

## Set up

Follow [Quick start](README.md#quick-start). No keys are needed to run the agent, the tests or the evaluation.

## How the code is organised

| Layer | Holds | May import |
|---|---|---|
| `domain` | Entities, rules, use cases, prompts, interfaces | Nothing outside itself |
| `infrastructure` | LangGraph, MCP client, search, ontology, GitHub, Claude | `domain` |
| `presentation` | API, MCP server, command line, web pages | `infrastructure`, `domain` |
| `bootstrap` | Settings and wiring | Everything |

`import-linter` checks this in `make boundaries` and in CI.

## Every change includes

- **Tests.** New behaviour comes with a test. A bug fix comes with a test that fails without it.
- **Docs.** Update the matching file in [`docs/`](docs) when behaviour, a number or a setting changes.
- **Green checks.** Run this before you commit:

  ```bash
  cd triage-backend && make check
  ```

## Rules for measuring

- Choose weights and settings on the **dev** split only. The test split is for the final score.
- Never lower the saved baseline to make CI pass. If a drop is worth it, explain why in the pull request.
- Report what was not measured as clearly as what was.

## Commits

- One logical change per commit, with its tests and docs.
- A short subject that says what changes, for example `Fit the demo into 512 MB for Render's free plan`.
- Never commit secrets. `.env` files are ignored by git.

## Common tasks

**Change how areas are ranked.** Edit `domain/services/area_ranker.py`, choose weights with `scripts/tune.py`, then run `make eval`.

**Add a tool.** Add its interface in `domain/interfaces/services/`, implement it in `infrastructure/`, and register it in `presentation/mcp/triage_mcp_server.py` as read-only. Raise `UpstreamBusyError` when trying again can help, and any other `DomainError` when it cannot.

**Try another embedding model.** Implement `Embedder` in `infrastructure/search/embedder.py` and compare it with `scripts/compare_retrieval.py`.

**Change code shown on the walkthrough page.** Record it again with `PYTHONPATH=src uv run python -m scripts.build_walkthrough`. A test fails if you forget.

**Rebuild the data.** Clone Zephyr with its history and run `uv run python scripts/build_corpus.py --zephyr <path>`.
