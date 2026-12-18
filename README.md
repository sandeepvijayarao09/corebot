# Corebot

> **The source code for this project is private.** This repository holds its documentation only. For code access, a demo or collaboration, reach me through [Sandeep Vijayarao](https://sandeepvijayarao.com).

A personal AI companion that lives on your computer. Talk to it, type to it, show it images and
files, or let it sit quietly in your meetings and take notes. Replies come from Claude, through
your own Claude login. Everything else (your history, facts, meeting notes and files) stays in
one folder on your machine.

```
 you ──▶ voice page (Personal / Meeting) ─┐
     ──▶ chat page                        ├──▶ Corebot server ──▶ claude CLI ──▶ Claude
     ──▶ terminal                         ┘    (your computer)     (your login)
                                                    │
                                                    └──▶ data/  history · facts · notes · files
```

## What it does

| | |
|---|---|
| **Personal mode** | Your companion. Tap the avatar and it greets you, then talks with you hands-free until you hang up. It remembers you across days and knows what was decided in your meetings. |
| **Meeting mode** | Listens quietly to an in-person or online meeting and never speaks. It writes a private note only when it can help, and saves meeting notes (summary, decisions, action items, transcript) when you stop. |
| **Type any time** | A message box with attachments: images, PDFs and text files, by button, paste or drag and drop. |
| **Pop out** | The whole panel floats over every app in Chrome, like picture-in-picture video. |
| **Screen awareness** | Optional. When you allow it, a fresh screenshot goes with each message so it can see what you're looking at. |
| **Long-term memory** | Keeps every conversation for good. The latest 120,000 characters go with each reply, older parts are summarized, and it can search everything you've ever said. A Memory panel shows and deletes what it knows. |
| **Mac app** | A native app with a round bubble that floats over every app, like a chat head. Click it and the conversation opens below it; drag it anywhere. Press **Call** to talk hands-free. No server needed. |
| **Use this Mac** | Mac app, optional. Ask by voice or typing and it opens apps and pages, clicks, types, and changes volume, brightness and Wi-Fi. Claude gets a masked text list of the screen, not video, and it asks before sending, buying or deleting anything. |
| **Think in parallel** | Optional. Three drafts are written at the same time from different angles, all seeing your history, then merged into one better reply. |
| **Tools** | Exact arithmetic, the time in any city, web search, and remembering or forgetting facts. |
| **Team deploy** | The same code runs on a server for your company, with company sign-in and separate history for each person. |

## Quick start

You need [Claude Code](https://claude.com/claude-code) (signed in with your own Claude account),
[uv](https://docs.astral.sh/uv/) and Chrome. It works on macOS, Linux and Windows.

```bash
claude auth login
```

```bash
uv run python -m corebot serve
```

Open **http://127.0.0.1:8787/voice**, pick **Personal**, tap the avatar and allow the microphone.
The text chat is at http://127.0.0.1:8787, and `uv run python -m corebot` chats in the terminal.

On a Mac, the easiest way is the app: download `Corebot-2.2.0.dmg` from the
[latest release](https://github.com/sandeepvijayarao09/corebot/releases), drag Corebot to
Applications and open it. It needs only Claude Code, signed in. See [the Mac app](docs/macos.md).

To keep the web pages running all the time on a Mac, starting at login:

```bash
./deploy/install.sh
```

## Documentation

| Guide | For |
|---|---|
| [The Mac app](docs/macos.md) | Installing, permissions, where data lives, building, signing and notarizing |
| [User guide](docs/user-guide.md) | Using both modes, typing and attachments, pop-out, meeting notes, voices |
| [Memory and chat history](docs/memory.md) | The four memory layers, summaries, search, facts, managing and tuning memory |
| [Architecture](docs/architecture.md) | How a message flows, the files, the prompts, the security model |
| [HTTP API](docs/api.md) | Every endpoint, with requests, responses and errors |
| [Development](docs/development.md) | Setup, code style (Google), tests, adding a tool, changing prompts |
| [Privacy and security](docs/privacy-and-security.md) | What leaves your computer, what's stored, what's protected |
| [Deploying for a team](docs/deploy.md) | Docker, company sign-in, settings |
| [Troubleshooting](docs/troubleshooting.md) | Fixes for common problems |
| [Changelog](CHANGELOG.md) | What changed and when |

## Project at a glance

About 1,400 lines of Python with no dependencies outside the standard library, three web pages
with no build step, and SQLite. All code follows Google's style guides. The `claude` CLI does the model work.

```
corebot/
  bot.py        the loop: prompt -> Claude -> tools -> reply -> save -> summarize
  llm.py        calls `claude -p` and reads back a structured reply
  tools.py      calculator, current time, tool runner
  memory.py     SQLite: history, search, summaries, facts, meeting notes
  server.py     web server for the pages and the API
  static/       the chat, voice and bubble pages (.html, .css, .js), avatar.webp
macos/              the native Mac app (Swift, SwiftUI): engine, app, tests, release scripts
desktop/            the earlier bubble app (Electron), which needs the web server running
prompts/            Corebot's instructions, one file per mode
deploy/             always-on service for macOS
scripts/check.sh    every format, lint, type and test check in one command
tests/              35 Python and 29 JavaScript unit tests, 51 live end-to-end checks
                    (the Mac app's 28 Swift tests live in macos/Tests)
```

> **The avatar is original.** `corebot/static/avatar.webp` is generated by
> `corebot/static/avatar-src/make-avatar.swift` — gradients and geometry only, no photograph
> and no likeness of any person. Re-render it with
> `swift make-avatar.swift avatar.png && cwebp -q 90 avatar.png -o ../avatar.webp`.

## License

[MIT](LICENSE)
