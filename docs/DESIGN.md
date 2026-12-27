# Design decisions

| Decision | Why | What it costs |
|---|---|---|
| A fixed graph, not a free-running agent | The steps are known. Each can be tested, saved and measured alone | It cannot decide to search again with other words |
| Rank by evidence first, model second | Works offline, costs nothing, gives CI the same input every run, and explains itself | Weaker on titles that share no words with past issues |
| Tools behind MCP | Any MCP client can use them, and they can be deployed apart from the agent | A connection per call |
| BM25 and vectors merged by rank | Best or equal best on the dev split in every setting tried | Two indexes to build at start-up |
| LSA embeddings | Learned from the corpus, so no download or key is needed | Knows only words in the corpus. `Embedder` is the place to swap in a neural model |
| 200-word chunks | 400 words scored one more issue out of 194, too little to justify longer evidence | |
| Chroma in memory | About 7,000 vectors rebuild in seconds, so there is nothing to keep in sync | Start-up time; a larger corpus needs a stored index |
| SQLite for saved runs | One file, survives restarts | One API process only: the review lock is in memory |

## Retries

A tool error carries `retryable` across MCP, because only the server knows whether trying again can help.

- Retried up to three times, waiting longer each time with jitter: timeouts, dropped connections, GitHub 429, 5xx and rate limits.
- Never retried: a missing issue, bad input, a refused token.
- A server that asks for a wait of more than 8 seconds is treated as down at once.

## Untrusted text

Anyone can write an issue, so its text is treated as data. It is escaped inside tags in the prompt, the model's area must come from a fixed list, its draft must pass the citation check, a person reviews every reply, and no tool can write anywhere.
