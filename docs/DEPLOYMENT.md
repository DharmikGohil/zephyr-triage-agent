# Deployment

The API image also serves the demo page at `/`, with the MCP server inside the same process.

## Render, free plan

`render.yaml` describes the service. To create it by hand instead: a web service from this repository's public URL, runtime Docker, root directory `triage-backend`, plan Free, health check path `/health`, and the variables `PUBLIC_DEMO=true` and `DOC_SEARCH_MODE=keyword`.

- The free plan has 512 MB of memory. `DOC_SEARCH_MODE=keyword` leaves out the documentation vectors to fit. On the dev split, that changes the docs hit rate from 52% to 50%. Finding the area is not affected.
- A free service sleeps after 15 minutes without visitors, and the next visitor waits while it starts.
- CI runs this setup in a container limited to 512 MB.

## Railway

Set the root directory to `triage-backend`; `railway.json` does the rest. Add `PUBLIC_DEMO=true`. With the documentation vectors it needs about 700 MB of memory.

## What `PUBLIC_DEMO` changes

Anyone can use the demo, so it:

- asks for no token
- never uses a language model, even when a key is set
- does not read live issues from GitHub
- allows 30 runs a minute in total, for all visitors together
- keeps the newest 200 runs; all are lost on a redeploy, as there is no volume

For private use, leave it unset and set `API_TOKEN` and `MCP_TOKEN`. The page works only without a token.
