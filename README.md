# ATLAS

ATLAS is a local-first Windows desktop AI companion.

## Phase 5 — Memory, personalization, and learning

ATLAS supports explicit local memories, profile facts, preferences, opt-in conversation context, and reminders.

- `remember I prefer short answers`
- `what do you remember`
- `forget <id>`
- `my name is Alex`
- `set preference language to English`
- `show my profile`
- `privacy status`
- `privacy memory off|on`
- `privacy context off|on`
- `remind me in 30 minutes to stretch`
- `list reminders`
- `check reminders`
- `forget reminder <id>`
- `clear all memory`, then `confirm clear all memory`

Conversation context is disabled by default. Personal memory is stored only through explicit commands and remains in `data/atlas_memory.sqlite3`. Turning memory off blocks reading and writing personal facts but does not erase stored data; use `confirm clear all memory` to erase it.

## Run

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[test,desktop,llm,voice]"
python main.py
pytest
```
