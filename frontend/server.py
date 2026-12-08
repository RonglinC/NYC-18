"""FastAPI launcher wrapping ADK Web (`get_fast_api_app`).

Useful both for Cloud Run deployment and for mounting custom Front End routes
alongside the built-in `adk web` developer UI.
"""

import os
from pathlib import Path

import uvicorn
from google.adk.cli.fast_api import get_fast_api_app

FRONTEND_DIR = Path(__file__).resolve().parent

app = get_fast_api_app(
    agents_dir=str(FRONTEND_DIR),
    web=True,
)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    uvicorn.run(app, host="0.0.0.0", port=port)
