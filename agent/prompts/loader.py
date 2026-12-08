"""Prompt loader for standalone editable agent Markdown prompts."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parent


@lru_cache(maxsize=16)
def _read_prompt_cached(name: str) -> str:
    path = PROMPTS_DIR / f"{name}.md"
    if not path.exists():
        raise FileNotFoundError(f"Prompt file not found: {path}")
    return path.read_text(encoding="utf-8").strip()


def load_prompt(name: str) -> str:
    """Loads `agent/prompts/{name}.md`. Set `PROMPT_HOT_RELOAD=true` in dev to reload live."""
    if os.getenv("PROMPT_HOT_RELOAD", "false").lower() == "true":
        path = PROMPTS_DIR / f"{name}.md"
        if not path.exists():
            raise FileNotFoundError(f"Prompt file not found: {path}")
        return path.read_text(encoding="utf-8").strip()
    return _read_prompt_cached(name)


def list_prompt_files() -> dict[str, str]:
    """Returns mapping of prompt key -> file path for diagnostics and tests."""
    return {p.stem: str(p) for p in sorted(PROMPTS_DIR.glob("*.md"))}
