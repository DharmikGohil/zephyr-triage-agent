# Zephyr Triage Agent

**Reads a Zephyr RTOS issue, works out which subsystem it belongs to, finds similar fixed issues and docs, and drafts a reply for a person to approve.**

**[Live demo](https://zephyr-triage-agent.onrender.com)** and **[a walkthrough of one run](https://zephyr-triage-agent.onrender.com/inside)**. The free server sleeps when nobody visits, so the first load can take a minute or two.

Built with LangGraph, MCP, Chroma, an RDF/OWL ontology, FastAPI and Python 3.12.

## Results

Scored on the 194 newest issues of the dataset, none of which the agent has seen. No language model was used.

| Measure | Score |
|---|---|
| Right area first | **60.3%** |
| Right area in the top three | **73.7%** |
| Always guessing the most common area | 9.8% |
| A top-four doc passage is from the right area | 51% |

The agent sees only the issue title, because that is what the dataset holds. How the labels were made, and what these numbers do not show, is in [Evaluation](docs/EVALUATION.md).

## How it works

```mermaid
flowchart LR
  I[Issue] --> G
  subgraph Agent[LangGraph workflow]
    G[gather] --> C[classify] --> D[check duplicate] --> W[draft] --> R{{person reviews}}
  end
  G <-->|MCP, with retries| M[MCP server<br/>4 read-only tools]
  M --> S[(Fixed issues<br/>BM25 + Chroma)]
  M --> K[(Zephyr docs<br/>BM25 + Chroma)]
  M --> O[(Hardware ontology<br/>RDF + SPARQL)]
  M --> H[GitHub API<br/>read only]
  R --> A[Approved, edited or rejected]
```

- **Every run stops for a person.** It is saved to SQLite and continues after a restart. Nothing is ever posted to GitHub.
- **Tools fail, so failure is designed for.** Timeouts and busy servers are retried; a wrong token or a missing issue is not. If one search stays down, the run continues and the reviewer is told what is missing.
- **No invented references.** A model's draft that mentions an issue, link, commit or person the tools did not return is thrown away for a plain template.
- **The model is optional.** With an Anthropic key, Claude reorders the shortlist and writes the draft. It cannot choose an area outside the shortlist.

## Quick start

Needs [uv](https://docs.astral.sh/uv/). No keys are required.

```bash
cd triage-backend
uv sync
PYTHONPATH=src uv run python -m bootstrap.cli "drivers: can: mcan: wrong timing on nucleo_g474re"
```

The demo page is at `/`, and `/inside` follows one bug through the whole system with the code and data of each step.

Other commands: `make dev` (API and demo page on port 8000), `make mcp` (MCP server on port 8001), `make eval`, `make check` (everything CI runs).

To run the API and the MCP server as two containers:

```bash
API_TOKEN=choose-one MCP_TOKEN=choose-another docker compose up --build
```

## Documentation

- [Architecture](docs/ARCHITECTURE.md): layers, folders and the path of one issue
- [Design decisions](docs/DESIGN.md): what was chosen, and what it cost
- [Where knowledge lives](docs/KNOWLEDGE.md): ontology, search index or prompt
- [Evaluation](docs/EVALUATION.md): ground truth, experiments and why it misses
- [API and tools](docs/API.md)
- [Deployment](docs/DEPLOYMENT.md)
- [Limitations](docs/LIMITATIONS.md)

Data comes from the Zephyr repository under Apache-2.0; see [the notice](triage-backend/data/NOTICE.md). This project is not affiliated with the Zephyr Project.
