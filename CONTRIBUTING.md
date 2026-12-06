# Contributing to termTube

1. Check open issues and milestones on GitHub.
2. Create a virtual environment with `uv sync --extra dev`.
3. Run tests before committing:
   ```bash
   .venv/bin/pytest -v
   ```
4. Keep modules small, document architectural decisions in `doc/architecture/architecture-decisions.md`, and never introduce telemetry or plain-text credential storage.
