# Deployment

The API image also serves the demo page at `/`. It runs on Railway as one service, with the MCP server inside the same process.

1. In Railway, create a service from this GitHub repository.
2. In Settings, set **Root directory** to `triage-backend`. `railway.json` does the rest.
3. In Variables, add `PUBLIC_DEMO` = `true`.
4. In Settings, under Networking, generate a domain. `/health` answers `{"status":"ok"}`.

It needs about 700 MB of memory.

## What `PUBLIC_DEMO` changes

Anyone can use the demo, so it:

- asks for no token
- never uses a language model, even when a key is set
- does not read live issues from GitHub
- allows 30 runs a minute in total, for all visitors together
- keeps the newest 200 runs; all are lost on a redeploy, as there is no volume

For private use, leave it unset and set `API_TOKEN` and `MCP_TOKEN`. The page works only without a token.
