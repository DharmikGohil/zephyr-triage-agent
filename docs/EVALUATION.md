# Evaluation

## Ground truth without hand labelling

1. Release notes 2.6 to 3.3 list the issues each release fixed, with titles.
2. Commit messages say which issue they fix (`Fixes #12345`).
3. The files each fix changed are matched to areas with `MAINTAINERS.yml`.

An issue's true areas are therefore **the areas whose code changed to fix it**. A suggestion is right when it is one of them. Fixes touching more than 40 files are left out.

The 970 issues are split by age, so the agent never learns from an issue newer than one it is tested on.

| Split | Issues | Used for |
|---|---|---|
| corpus | 582 | what the agent searches |
| dev | 194 | choosing weights and search settings |
| test | 194 | the reported score |

## Results without a language model

| Split | Top 1 | Top 3 | Most common area |
|---|---|---|---|
| dev | 61.9% | 75.3% | 10.3% |
| test | 60.3% | 73.7% | 9.8% |

The run with Claude (`--model`) is implemented but **has not been measured yet**.

## Why it misses

Each miss is traced along the path the information takes.

| Cause | Test misses |
|---|---|
| Agent: the right area was in the evidence but ranked lower | 57 |
| Retrieval: no similar issue from the right area was found | 19 |
| Data: no past issue in that area | 1 |

Ranking is where the next improvement is. Many of these are failing tests, where the title names the test but the fix was somewhere else.

## Search experiments, on dev

A result is right when it belongs to one of the issue's true areas. Hit@5 means at least one of the first five is right.

| Index | Method | Chunk words | Hit@5 | MRR |
|---|---|---|---|---|
| issues | BM25 | | 76.3% | 0.648 |
| issues | vectors | | 73.2% | 0.651 |
| issues | **both** | | **76.8%** | **0.662** |
| docs | both | 100 | 51.0% | 0.454 |
| docs | **both** | **200** | **52.1%** | **0.461** |
| docs | both | 400 | 52.6% | 0.472 |

The differences between chunk sizes are one to three issues, so they are not evidence that one size is better. All rows are in [`retrieval.json`](benchmarks/retrieval.json).

## In CI

Every push scores the test split and fails if top 1, top 3 or the docs hit rate falls more than two points below the saved report. The tolerance is needed because Chroma's approximate index can differ by an issue between runs.

## Run it

```bash
cd triage-backend
make eval                                                  # what CI runs
PYTHONPATH=src uv run python -m scripts.evaluate --model   # with Claude, needs a key
PYTHONPATH=src uv run python -m scripts.compare_retrieval
PYTHONPATH=src uv run python -m scripts.tune               # reads dev only
```

To rebuild the data, clone Zephyr with its history and run `uv run python scripts/build_corpus.py --zephyr <path>`.
