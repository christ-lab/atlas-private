# ATLAS

Local-first Windows desktop AI companion with animated avatar, voice, tray mode, and approval-gated agents.

## Run (Windows)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[test,desktop,llm,voice]"
Copy-Item .env.example .env
python main.py
```

Voice recognition is local. Click **Start voice** and say **“Hello Atlas”**, **“Hi Atlas”**, **“Hey Atlas”**, **“Hello Friend”**, or **“Hi Friend”**, followed by a command. TTS uses the local system voice. The first voice start downloads the configured Whisper model. Voice is optional; install `.[voice]` if it is unavailable.

Close the window to minimize ATLAS to the system tray; choose **Quit ATLAS** from the tray menu to stop background services. Agent schedules and pending approvals persist under `data/agents/`. Schedules queue tasks for explicit approval; they never execute unattended. The global kill switch blocks all tool execution and approvals.

API keys belong only in the ignored local `.env`; rotate credentials exposed in chat or source control. No microphone audio is sent to cloud services.

Run tests with `pytest`.
