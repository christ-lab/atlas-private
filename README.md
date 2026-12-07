# ATLAS

Local-first Windows desktop AI companion.

## Run

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python main.py
```

Add `NVIDIA_API_KEY` to `.env` for NVIDIA NIM. If it is absent or unavailable, ATLAS falls back to local Ollama when it is running.

```powershell
ollama pull llama3.2:3b
ollama serve
```

## MVP tools

- `open notepad`
- `open calculator`
- `open browser`
- `take note: text`
- `read clipboard` (requires confirmation)

Every tool call is risk-scored and passes through the confirmation/routing gate before execution. The NVIDIA key and local Ollama key are never written into source files.
