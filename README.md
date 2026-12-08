# ATLAS

ATLAS is a local-first Windows desktop AI companion built incrementally around a small, testable core.

## Phase 3: Agent Factory and Agent Manager

- Create local YAML agent specs with bounded intervals, run counts, and recursion limits.
- Preview supported ATLAS tool tasks with a dry run; unsupported/free-form commands are rejected.
- Scheduler only creates pending approval requests. It never executes a task automatically.
- Review, approve, reject, pause, resume, or delete agents and pending work in the desktop Agent Manager.
- Global kill switch blocks all tool execution and approval while active.
- Agent YAML and pending approval state stay in the local `data/agents/` directory.

## Run on Windows

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[test,desktop,llm]"
python main.py
```

Run the test suite with `pytest`.

Create `.env` for optional providers (`NVIDIA_API_KEY`, `GEMINI_API_KEY`, `PIXABAY_API_KEY`). Never commit API keys; rotate any key exposed in chat or source control.

Without PySide6, the headless demo remains available:

```powershell
python main.py --headless "take note buy milk"
python main.py --headless "weather Nairobi"
```
