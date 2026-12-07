# ATLAS

ATLAS is a local-first Windows desktop AI companion built incrementally around a small, testable core. The first slice intentionally avoids coupling the orchestrator to PySide6, audio, or a specific LLM provider.

## Design rules

1. **The core is provider-agnostic.** A deterministic local parser works without network access; an LLM adapter can be added later.
2. **Every action is typed.** Intents become `ToolCall` objects before execution.
3. **Safety is a hard boundary.** Tools cannot be invoked directly; the `SafetyGate` must approve them.
4. **Events drive avatar state.** The avatar reacts to pipeline events, not arbitrary UI timers.
5. **Degraded mode is normal.** Missing optional dependencies or unavailable providers produce a visible status, not a crash.

## Current vertical slice

- Typed domain models and event bus
- Avatar state machine with all requested states
- Kill switch
- Safety routing (`AUTO`, `ASK`, `HUMAN_ONLY`)
- Three safe tools: open allowlisted app, save a note, read clipboard through an injected adapter
- Deterministic command parser
- Headless CLI demo and optional PySide6 desktop window
- Optional NVIDIA NIM chat provider with timeout, retries, and offline fallback
- NVIDIA `Retry-After` parsing and a CLOSED/OPEN/HALF_OPEN circuit breaker
- Optional Gemini `generateContent` fallback provider
- Optional Pixabay image search with local 24-hour cache and request spacing
- Open-Meteo weather lookup through `weather <city>` and a desktop weather shortcut
- Procedural animated avatar window driven by the ATLAS event/state machine
- Explicit `research <URL>` command with bounded page fetching and summarization
- Desktop notes panel for listing, Markdown rendering, Markdown/HTML export, refreshing, and confirmed deletion
- Unit tests for safety, routing, state transitions, and tools

## Run on Windows

1. Extract the ZIP file, open PowerShell in the extracted `atlas` folder, and create a virtual environment:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[test,desktop,llm]"
```

2. Run the desktop window:

```powershell
python main.py
```

3. Run the tests:

```powershell
pytest
```

Create the local environment file before using NVIDIA:

```powershell
Copy-Item .env.example .env
notepad .env
```

Set `NVIDIA_API_KEY` to a newly rotated key. Optional settings include
`NVIDIA_MODEL`, `NVIDIA_TIMEOUT_S`, `NVIDIA_MAX_RETRIES`,
`NVIDIA_CIRCUIT_FAILURES`, and `NVIDIA_CIRCUIT_COOLDOWN_S`. When the key is
present, normal chat and research summaries use NVIDIA NIM. If the provider is
unavailable, ATLAS returns a clear error or uses the offline response path; it
never logs the key.

ATLAS uses Gemini only when NVIDIA is not configured:

```ini
GEMINI_API_KEY=your_new_gemini_key
GEMINI_MODEL=gemini-2.5-flash
```

Pixabay is exposed as a separate image-search client and is not called during
ordinary chat:

```ini
PIXABAY_API_KEY=your_new_pixabay_key
PIXABAY_CACHE_DIR=data/cache/pixabay
```

Pixabay results are cached locally for 24 hours, requests are spaced to stay
below the documented rate window, and API keys are never logged.

Without PySide6, the headless demo still runs:

```powershell
python -m atlas --headless "take note buy milk"
python -m atlas --headless "read clipboard"
python -m atlas --headless "research https://example.com"
python -m atlas --headless "weather Nairobi"
```

### API keys and privacy

Copy `.env.example` to `.env` and add provider keys only when you want to use
those integrations. `.env` is ignored by Git. Rotate any key that has been
exposed; never paste secrets into source files, issue comments, or logs. ATLAS
keeps provider adapters optional, and no provider key is needed for the local
parser, notes, or headless demo.

The research command only fetches an explicitly supplied public HTTP(S) URL; it
does not crawl sites, submit forms, log in, or execute page code. In the desktop
window, the Notes panel renders Markdown and provides Export Markdown and Export
HTML actions. It lists saved notes and requires confirmation before deletion.
