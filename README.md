<div align="center">

# Zephyr Triage Agent

**Finds where a Zephyr RTOS bug belongs, shows the evidence, and drafts a reply for a person to approve.**

[![CI](https://github.com/DharmikGohil/zephyr-triage-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/DharmikGohil/zephyr-triage-agent/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1.3-1C3C3C?logo=langgraph&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-Streamable%20HTTP-11437F)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Chroma](https://img.shields.io/badge/vectors-Chroma-F0BF4C)
![Ontology](https://img.shields.io/badge/ontology-RDF%20%2B%20SPARQL-7BA3D1)

**[Live demo](https://zephyr-triage-agent.onrender.com)** ·
**[Inside the agent](https://zephyr-triage-agent.onrender.com/inside)** ·
[Results](#results) ·
[Architecture](#architecture) ·
[Quick start](#quick-start) ·
[Documentation](#documentation)

<a href="https://zephyr-triage-agent.onrender.com"><img src="docs/assets/live-run.gif" width="820" alt="A live run: search, vote, compare and draft light up one by one, then wires connect each similar bug to the area it supports" /></a>

<sub>A real run. The free server sleeps when nobody visits, so the first load can take a minute or two.</sub>

</div>

---

## Why this exists

[Zephyr](https://www.zephyrproject.org) is an open-source operating system for small devices such as sensors and wearables. It supports over a thousand boards and is split into areas, such as Bluetooth, CAN and networking, each known best by different people. Someone has to read every new bug, find the right area, check whether it was fixed before and write back.

This agent does that first pass and leaves the decision to a person.

- **Every answer shows its reasons.** You see which past bugs and which words led to the area.
- **A person always decides.** The run stops and waits. Nothing is ever posted to GitHub.
- **It says what it does not know.** A weak guess is called weak, and a failed search is named.
- **It is measured on real bugs.** Every test result can be opened and checked on the [live page](https://zephyr-triage-agent.onrender.com/#exam).

## Results

Scored on the 194 newest bugs in the dataset, which the agent never learned from. The right answer is the area where the real fix was made.

| Measure | Agent | Always guessing the most common area |
|---|---|---|
| Right area first | **60.3%** | 9.8% |
| Right area in the top three | **73.7%** | |

These scores use **no language model**. The agent can use Claude to reorder its shortlist and write the draft, but that has not been measured yet. It sees only bug titles, because that is what the dataset holds. Method, experiments and the cause of every miss: [Evaluation](docs/EVALUATION.md).

## How it works

```mermaid
flowchart LR
  A["1 · Gather<br/>three tools at once"] --> B["2 · Classify<br/>past bugs vote"]
  B --> C["3 · Duplicate<br/>fixed before?"]
  C --> D["4 · Draft<br/>only cited facts"]
  D --> E{{"5 · Person<br/>approve, edit, reject"}}
```

| Step | What happens | What stops it going wrong |
|---|---|---|
| **1. Gather** | Searches 582 fixed bugs and 802 doc pages, and looks up boards, chips and drivers | Retries only failures that may pass. One broken tool does not stop the others |
| **2. Classify** | Similar bugs vote for the area their fix touched; area names in the title count too | Only real Zephyr areas can be suggested, with or without a model |
| **3. Duplicate** | Compares the closest past bug, weighing rare words more | A high bar, since a wrong "duplicate" wastes the reporter's time |
| **4. Draft** | Writes a reply from what was found | A model's draft that cites an unknown bug, link, commit or person is thrown away |
| **5. Person** | Saves the run and waits, even across a restart | Two reviewers cannot both decide the same run |

## Screenshots

<table>
  <tr>
    <td colspan="2"><a href="https://zephyr-triage-agent.onrender.com/inside"><img src="docs/assets/inside-the-agent.gif" alt="The walkthrough: the plan of the system lights up step by step, next to the data and the code of each step" /></a><br/><sub><b>Inside the agent.</b> One recorded run, with the real data and the real code of every step</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/assets/duplicate.jpg" alt="A bug marked as a possible duplicate, with wires from the evidence to each area" /><br/><sub><b>Evidence</b>: thicker wires share more words, and a possible duplicate is marked</sub></td>
    <td width="50%"><img src="docs/assets/review.jpg" alt="The drafted reply with approve and reject buttons" /><br/><sub><b>Review</b>: the agent stops until a person approves, edits or rejects</sub></td>
  </tr>
  <tr>
    <td><img src="docs/assets/test-bugs.jpg" alt="194 squares, one for each test bug, with one opened to compare the agent and the real fix" /><br/><sub><b>Test bugs</b>: open any of the 194 and run it live</sub></td>
    <td><img src="docs/assets/failures.jpg" alt="What happens when a tool stays down: two retries, then the run continues without it" /><br/><sub><b>Failures</b>: which ones are retried, and what the person is told</sub></td>
  </tr>
</table>

## Architecture

```mermaid
flowchart LR
  UI["Web page"] -->|"live steps, one JSON per line"| API["FastAPI"]
  CLI["Command line"] --> AG
  API --> AG["LangGraph workflow"]
  AG --> DB[("SQLite<br/>saved runs")]
  AG <-->|"MCP, with retries"| MCP["MCP server<br/>4 read-only tools"]
  AG -.->|optional| LLM["Claude"]
  MCP --> B[("Fixed bugs<br/>BM25 + Chroma")]
  MCP --> D[("Documentation<br/>BM25 + Chroma")]
  MCP --> O[("Hardware ontology<br/>RDF + SPARQL")]
  MCP --> G["GitHub API<br/>read only"]
```

- **Clean layers, checked by CI.** `domain` holds the rules and imports no framework. `import-linter` fails the build if a layer reaches outwards.
- **Tools live behind MCP.** They run inside the API process or as a separate server with a token. The agent's code is the same in both.
- **Exact facts are looked up, not searched for.** Which chip a board uses has one right answer, so it is in an ontology generated from Zephyr's own files.
- **CI guards the score.** Each push runs the agent on all 194 test bugs and fails if accuracy drops. It also runs the container in 512 MB of memory.

More: [Architecture](docs/ARCHITECTURE.md), [Design decisions](docs/DESIGN.md), [Where knowledge lives](docs/KNOWLEDGE.md).

## Quick start

You need [uv](https://docs.astral.sh/uv/). No keys are required.

```bash
git clone https://github.com/DharmikGohil/zephyr-triage-agent.git
cd zephyr-triage-agent/triage-backend
uv sync
make dev                    # then open http://localhost:8000
```

Or triage one bug in the terminal:

```bash
PYTHONPATH=src uv run python -m bootstrap.cli "drivers: can: mcan: wrong timing on nucleo_g474re"
```

| Command | What it does |
|---|---|
| `make dev` | API and web page on port 8000 |
| `make mcp` | MCP server alone on port 8001 |
| `make eval` | Scores the agent on the 194 test bugs |
| `make check` | Lint, types, layer rules, tests and the evaluation |

To run the API and the MCP server as two containers:

```bash
API_TOKEN=choose-one MCP_TOKEN=choose-another docker compose up --build
```

Every setting is explained in [`.env.example`](triage-backend/.env.example).

## Project structure

```
zephyr-triage-agent/
├── triage-backend/
│   ├── src/
│   │   ├── domain/           rules: ranking, duplicate check, citation check, use cases
│   │   ├── infrastructure/   LangGraph, MCP client, search, ontology, GitHub, Claude
│   │   ├── presentation/     API, MCP server, command line, web pages
│   │   └── bootstrap/        settings, wiring, entry points
│   ├── data/                 bugs, docs, ontology and test sets, built from Zephyr's history
│   ├── scripts/              build the data, tune, compare searches, evaluate
│   └── tests/                API, MCP, workflow and evaluation tests
└── docs/                     decisions, method, limits and saved benchmark results
```

## Documentation

| Read | For |
|---|---|
| [Architecture](docs/ARCHITECTURE.md) | Layers, folders and the path of one bug |
| [Design decisions](docs/DESIGN.md) | What was chosen, why, and what it cost |
| [Where knowledge lives](docs/KNOWLEDGE.md) | Ontology, search index or prompt |
| [Evaluation](docs/EVALUATION.md) | Ground truth, experiments and why it misses |
| [Limitations](docs/LIMITATIONS.md) | What it cannot do, and what is not measured |
| [API and tools](docs/API.md) | Endpoints, errors and the four MCP tools |
| [Deployment](docs/DEPLOYMENT.md) | Render, Railway and the public demo settings |
| [Contributing](CONTRIBUTING.md) | Workflow, checks and common tasks |

## Known limits

- It cannot tell that a title is not about Zephyr. "My phone battery drains fast" gets a confident wrong answer.
- Duplicate detection works on clear repeats, but its accuracy is not measured.
- Confidence is a share of the evidence, not a chance of being right.

The full list is in [Limitations](docs/LIMITATIONS.md).

## How AI tools were used

This project was built with Claude Code. The choices, the measurements and the mistakes are written down in [the docs](docs) and on the [walkthrough page](https://zephyr-triage-agent.onrender.com/inside), so that every part can be explained and checked.

## Data and credits

The bug titles, documentation and hardware facts come from the [Zephyr Project](https://github.com/zephyrproject-rtos/zephyr) under Apache-2.0; see [the notice](triage-backend/data/NOTICE.md). The Barlow typeface is used under the SIL Open Font License. This project is not affiliated with or endorsed by the Zephyr Project.
