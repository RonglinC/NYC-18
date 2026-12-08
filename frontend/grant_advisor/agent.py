"""ADK Web entry point re-exporting the 4-agent Track 3 CouncilBriefingCoordinator."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.agent import root_agent  # noqa: E402, F401
