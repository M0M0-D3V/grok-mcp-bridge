import os

import httpx
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

load_dotenv()
port = int(os.environ.get("PORT", 8000))
mcp = FastMCP("grok-bridge", host="0.0.0.0", port=port)

@mcp.tool()
def ask_grok(question: str) -> str:
    """Ask Grok a question and return its answer."""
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
            "messages": [{"role": "user", "content": question}]
        },
    timeout=60)
    response.raise_for_status()
    # 3. return the answer from response.json()["choices"][0]["message"]["content"]
    return response.json()["choices"][0]["message"]["content"]

if __name__ == "__main__":
    mcp.run(transport="streamable-http")