"""ADK Web package entry point for the Community Economic Resilience Grant Advisor."""

try:
    from . import agent
except ImportError:
    agent = None  # Allows dashboard mock_data imports when google-adk is not installed locally

__all__ = ["agent"]
