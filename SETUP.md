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

## 4. Show the guide

From the same folder, run `uv run recap.py guide`. It makes one page with ten moving templates to choose from and prints where it is. If you can publish an artifact, publish that file as it is, as a private page, and give the user the link. If your tool wants an `index.html`, or only takes files from the folder you are in, make it there with `--work .` and serve it as `index.html`. If you can't, run it again with `--open` to open it in their browser.

## 5. Permission, Mac only

Reading the Photos library needs Full Disk Access for the app you are running in (Claude, Terminal or an editor). Tell the user in one line, after they have the guide, because this restarts the app: System Settings > Privacy & Security > Full Disk Access, switch on that app, then quit and reopen it. Only the user can do this. They can switch it off again later. It isn't needed if they'd rather give you a folder of photos.

## 6. Report

Tell the user, briefly:

- the skill is installed, and where
- the permission step, if they're on a Mac
- next: pick a template on the page, copy the message it writes, and paste it into a new session (after the permission step). Or start a new session and say "Make my 2026 wrap-up video"

## Removing

Delete `~/.claude/skills/year-wrap-up/` (and `~/.codex/skills/year-wrap-up/`). Finished videos and copied photos are in `~/Movies/Year wrap-up`.
