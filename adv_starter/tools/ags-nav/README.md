# AGS navigation and knowledge tools

Use these small, local tools for targeted questions about an existing AGS 3.6.3 game. Run commands from that game's root. The tools do not edit the game or read its book source. `ags-index.py build` writes a disposable local index; the other commands are read-only. Read the source guide and cited passage when narrative fidelity matters.

```powershell
# Small, bounded facts and source locations. Use --json for machine output.
python tools/ags-nav/ags_find.py --project . character cSlimKnitter
python tools/ags-nav/ags_find.py --project . dialog dDoctor
python tools/ags-nav/ags_find.py --project . text "a known line"
python tools/ags-nav/ags_find.py --project . symbol MemorySignDocument
python tools/ags-nav/ags_find.py --project . refs oPen --room 3

# Read native room data in a temporary copy using 32-bit PowerShell.
& "$env:WINDIR/SysWOW64/WindowsPowerShell/v1.0/powershell.exe" -ExecutionPolicy Bypass -File tools/ags-nav/Inspect-Room.ps1 -Project . -Room 3 -Name oPen

# Retrieve just the relevant curated AGS knowledge-base entry.
python tools/ags-nav/ags-kb.py "character event"

# Optional graph-like project index; rebuild after changes.
python tools/ags-nav/ags-index.py build --project .
python tools/ags-nav/ags-index.py query cSlimKnitter --project .
python tools/ags-nav/ags-index.py status --project .
```

Run `python tools/ags-nav/ags_find.py --help` and each subcommand's `--help` for options. Locators inspect the current files; prefer them over an index for a single known target. Text/symbol searches scan root AGS scripts and Game.agf, not binary room files or the source book. Room inspection requires the installed 32-bit AGS 3.6.3 native libraries and reports native hotspot/object events, not mask geometry or runtime behavior.

The index records file hashes, script function locations, character event registrations and dialog names in `.ags-index/project.json`, which its own `.gitignore` keeps local. It records possible script calls using a simple regex, labelled **heuristic**, not a full AGS parser. It does not index `.crm` events, source, artwork, dynamic calls or game state; use the room inspector for actual room events. `status` reports stale files; `query` warns if stale. Inspect the actual handler and event binding before editing. A graph result, successful compile or static audit cannot establish playability.

The curated `knowledge.json` describes general AGS and Tumbleweed practices; it is not project memory and does not contain the book. Start with `ags-kb.py` for a focused rule, then the appropriate locator for the current game. Changes to code, resources or narrative decisions must still be implemented, built and verified. Use `tools/action-helper/FAST-EDITS.md` for bounded edit recipes and `tools/room-workflow/README.md` for an authorized new room.
