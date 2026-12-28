# Set up the year wrap-up skill

You are installing this on the user's computer. Paths that don't start with `~` are relative to this repo.

## 1. Check uv

`uv --version`. It runs the scripts and fetches what they need by itself. If it's missing:

- Mac or Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`
- Windows: `winget install astral-sh.uv`

Open a new shell if the command isn't found straight after. FFmpeg is not required: the scripts bring their own if the computer has none.

## 2. Install the skill

Copy `skills/year-wrap-up/` to `~/.claude/skills/year-wrap-up/`, replacing an older copy of this same skill. Create `~/.claude/skills/` if it's missing.

If Codex is installed (`~/.codex` exists), copy it to `~/.codex/skills/year-wrap-up/` too.

Change nothing else.

## 3. Check it runs

From the installed `scripts/` folder, run `uv run recap.py styles`. The first run downloads a few packages. It should list ten videos.

## 4. Permission, Mac only

Reading the Photos library needs Full Disk Access for the app you are running in (Claude, Terminal or an editor). Tell the user now, in one line: System Settings > Privacy & Security > Full Disk Access, switch on that app, then quit and reopen it. Only the user can do this. They can switch it off again later. It isn't needed if they'd rather give you a folder of photos.

## 5. Report

Tell the user, briefly:

- the skill is installed, and where
- the permission step, if they're on a Mac
- next: start a new session and say "Make my 2026 wrap-up video"

## Removing

Delete `~/.claude/skills/year-wrap-up/` (and `~/.codex/skills/year-wrap-up/`). Finished videos and copied photos are in `~/Movies/Year wrap-up`.
