import os
from datetime import date

import httpx
import uvicorn
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

load_dotenv()
port = int(os.environ.get("PORT", 8000))
mcp = FastMCP("grok-bridge", host="0.0.0.0", port=port)

DAILY_LIMIT = int(os.environ.get("DAILY_CALL_LIMIT", 50))
usage = {"day": date.today(), "count": 0}

@mcp.tool()
def ask_grok(question: str) -> str:
    """Ask Grok a question and return its answer."""
    today = date.today()
    if usage["day"] != today:
        usage["day"] = today
        usage["count"] = 0
    if usage["count"] >= DAILY_LIMIT:
        return "Daily Grok limit reached. Try again tomorrow."
    usage["count"] += 1
    # 1. get the key with os.environ["XAI_API_KEY"]
    xai_api_key = os.environ.get("XAI_API_KEY")
    grok_model = os.environ.get("GROK_MODEL", "grok-4.7")
    # 2. POST to https://api.x.ai/v1/chat/completions
    #    headers: Authorization: Bearer <key>
    #    json: {"model": ..., "messages": [{"role": "user", "content": question}]}
    response = httpx.post(
        "https://api.x.ai/v1/chat/completions",
        headers={"Authorization": f"Bearer {xai_api_key}"},
        json = {
            "model": grok_model,
            "messages": [{"role": "user", "content": question}],
            "max_tokens": int(os.environ.get("GROK_MAX_TOKENS", 1000)),
        },
    timeout=60)
    response.raise_for_status()
    # 3. return the answer from response.json()["choices"][0]["message"]["content"]
    return response.json()["choices"][0]["message"]["content"]


class BearerAuth(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        expected = os.environ.get("BRIDGE_TOKEN")
        auth = request.headers.get("authorization", "")
        if not expected or auth != f"Bearer {expected}":
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        return await call_next(request)

if __name__ == "__main__":
    app = mcp.streamable_http_app()
    app.add_middleware(BearerAuth)
    uvicorn.run(app, host="0.0.0.0", port=port)