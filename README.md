# grok-mcp-bridge

A small Python [Model Context Protocol](https://modelcontextprotocol.io) (MCP) server that lets an MCP client such as Claude call xAI's Grok as a tool. It runs over streamable HTTP, so it can be deployed as a public HTTPS endpoint, and it protects that endpoint with a bearer token and a daily call limit so an exposed URL can't run up API costs.

**Why I built it:** I wanted my assistants across Claude and Grok to communicate with each other directly without needing me as the middle person.

## Features

- **`ask_grok` tool**: sends a question to Grok through the xAI chat completions API and returns Grok's reply.
- **Streamable HTTP transport**: served at `/mcp`, so any MCP client that supports remote servers can connect.
- **Bearer token auth**: every request must carry `Authorization: Bearer <BRIDGE_TOKEN>`; anything else gets `401 {"error": "unauthorized"}`.
- **Spending guardrails**: a daily call limit plus a per-request `max_tokens` cap on the xAI call.
- **Configurable model**: choose the Grok model with an environment variable.

## Tools

| Tool | Parameters | Returns | What it does |
| --- | --- | --- | --- |
| `ask_grok` | `question: str` | `str` | Sends `question` to Grok via `https://api.x.ai/v1/chat/completions` and returns the response text. |

`ask_claude` (Grok calling Claude) is planned; see [Roadmap](#roadmap).

## How it works

```
MCP client (e.g. Claude)
        │  HTTPS + Authorization: Bearer <BRIDGE_TOKEN>
        ▼
BearerAuth middleware ── no/invalid token ──► 401
        │
        ▼
FastMCP server (/mcp) ── ask_grok ──► daily call limit check
        │                                   │
        │                          limit reached ──► "Daily Grok limit reached. Try again tomorrow."
        ▼
xAI chat completions API (model = GROK_MODEL, max_tokens = GROK_MAX_TOKENS)
```

`server.py` builds the app with FastMCP's `streamable_http_app()`, wraps it in a Starlette `BaseHTTPMiddleware` (`BearerAuth`) that checks the token, and serves it with uvicorn on `0.0.0.0` and the port from `PORT`.

## Requirements

- Python 3.11 or newer (the pinned `starlette==1.10.0` requires Python 3.11+)
- An xAI API key
- Everything in `requirements.txt`, including `mcp==1.30.0` (pinned below 2.0; the 2.x release renamed FastMCP, which this server relies on), `httpx`, `uvicorn`, `starlette`, and `python-dotenv`

## Setup

```bash
git clone https://github.com/M0M0-D3V/grok-mcp-bridge.git
cd grok-mcp-bridge

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt
```

## Configuration

Put your settings in a `.env` file in the project root; `server.py` loads it with `python-dotenv`. `.env` is in `.gitignore`; never commit real keys or tokens.

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| `XAI_API_KEY` | Yes | none | Your xAI API key. |
| `BRIDGE_TOKEN` | Yes | none | Shared secret clients must send as `Authorization: Bearer <token>`. Use a long random string. If it is not set, every request is rejected with 401. |
| `GROK_MODEL` | No | `grok-4.7` | xAI model name. Check the xAI docs for current model names. |
| `GROK_MAX_TOKENS` | No | `1000` | `max_tokens` sent with each xAI request. |
| `DAILY_CALL_LIMIT` | No | `50` | Maximum `ask_grok` calls per day. |
| `PORT` | No | `8000` | Port the server listens on. Render sets this for you. |

Example `.env`:

```env
XAI_API_KEY=your-xai-api-key
BRIDGE_TOKEN=a-long-random-string
GROK_MODEL=grok-4.7
GROK_MAX_TOKENS=1000
DAILY_CALL_LIMIT=50
PORT=8000
```

## Authentication

All requests go through the `BearerAuth` middleware. A request without a matching `Authorization: Bearer <BRIDGE_TOKEN>` header is rejected with:

```
HTTP 401
{"error": "unauthorized"}
```

Configure your MCP client to send that header with every request to `/mcp`.

## Usage limits

- **Daily call limit:** `ask_grok` counts calls in memory. Once the count reaches `DAILY_CALL_LIMIT`, the tool returns `Daily Grok limit reached. Try again tomorrow.` instead of calling xAI.
- **Reset:** the counter resets at midnight in the server's local time (the code uses `date.today()`) and whenever the server restarts. Because it lives in memory, a restart also clears it, so treat it as a guardrail rather than a hard billing cap. Set a spending limit in your xAI account as well.
- **Response size:** each request to xAI sets `max_tokens` to `GROK_MAX_TOKENS` and uses a 60-second timeout.

## Running locally

```bash
python server.py
```

The MCP endpoint is then at `http://localhost:8000/mcp` (or `http://localhost:<PORT>/mcp` if you set `PORT`).

### Testing with MCP Inspector

```bash
npx @modelcontextprotocol/inspector
```

In the Inspector, choose the Streamable HTTP transport, enter your `/mcp` URL, and add the header `Authorization: Bearer <your BRIDGE_TOKEN>`. Connect, then call `ask_grok` from the Tools tab. Without the header, the connection is refused with a 401.

## Deploying to Render

1. Create a new **Web Service** on Render from this repository.
2. Set the **Build Command** to `pip install -r requirements.txt` and the **Start Command** to `python server.py`.
3. Under **Environment**, add `XAI_API_KEY`, `BRIDGE_TOKEN` and any optional variables from the table above. Render supplies `PORT`.
4. Deploy, then point MCP Inspector or your client at `https://<your-service>.onrender.com/mcp` with the bearer header.

Notes:

- The server binds to `0.0.0.0` and reads `PORT`, which Render requires.
- A request to `/` returns 404; that is expected, because the server only serves `/mcp`.
- A restart or redeploy resets the daily call counter.

## Roadmap

- [x] Phase 1: local `ask_grok` prototype, tested in MCP Inspector
- [x] Phase 2: deploy over streamable HTTP to Render
- [x] Phase 3: bearer token auth and spending limits
- [ ] Phase 4: system prompt that tells Grok which assistant is calling, a `get_feedback(code)` tool, this README, and portfolio polish (persistent call counter under consideration)
- [ ] Phase 5: `ask_claude` tool so Grok can call Claude, and connecting both sides

## Security notes

- Keep `XAI_API_KEY` and `BRIDGE_TOKEN` in `.env` locally and in your host's environment variables in production. Never commit them.
- Rotate `BRIDGE_TOKEN` if it is ever shared or exposed.
- Set a spending limit in your xAI account in addition to `DAILY_CALL_LIMIT`.
