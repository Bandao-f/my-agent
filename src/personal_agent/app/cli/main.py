"""CLI entry point for local Agent serving."""

from personal_agent.app.api.server import main

__all__ = ["main"]


if __name__ == "__main__":
    main()
