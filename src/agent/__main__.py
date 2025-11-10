"""Entry point for running the agent as a module.

Allows running via: python -m agent
"""

from __future__ import annotations

from agent.cli import app

if __name__ == "__main__":
    app()
