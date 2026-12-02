# Troubleshooting

Start with the status script (macOS service):

```bash
./deploy/status.sh
```

It shows whether the service is running, the health check, and the last log lines.

## Corebot doesn't answer

| Symptom | Fix |
|---|---|
| "Couldn't reach Corebot. Is it running?" | Start it: `uv run python -m corebot serve`, or `./deploy/install.sh` for the service. |
| Error says **Not logged in** | Run `claude auth login` and sign in, then try again. No restart needed. |
| Error says **credit balance is too low** | The CLI is using an API key with no credit. Sign in with your Claude plan instead (`claude auth login`), or add credit. |
| `install.sh` says "claude CLI not found" or "uv not found" | Install them and make sure `which claude` and `which uv` work in a new terminal. |
| `Bootstrap failed: 5` from `install.sh` | Run it again; launchd hadn't finished removing the old service. |
| Port 8787 is in use | Another program has it. Stop that program, or change `PORT` in `deploy/install.sh` and the `serve()` default in `server.py`. |
| Replies are slow | Each reply starts the `claude` CLI: 2–10 s is normal, web searches take longer. |

## Voice

| Symptom | Fix |
|---|---|
| "Allow microphone access" | Click the camera/mic icon in Chrome's address bar, allow the microphone for 127.0.0.1, and tap again. On a Mac, also check System Settings → Privacy & Security → Microphone → Google Chrome. |
| It hears me but never replies in Personal mode | It replies after you stop talking. Pause for a second. Check the status line says "listening". |
| It talks over itself or hears its own voice | Use headphones, or lower the volume. Tap the avatar to interrupt. |
| Voice sounds robotic | Pick another voice, or download a Premium voice: System Settings → Accessibility → Spoken Content → System voice → Manage Voices. |
| Voice list is empty | Reload the page; some browsers load voices late. |

## Meeting mode

| Symptom | Fix |
|---|---|
| It only hears me on a video call | It hears your microphone. Use speakers instead of headphones so it can hear the others. |
| It writes too many or too few notes | Adjust the rules in `MEETING` in `bot.py`. To review less often, raise the `2500` ms pause in `voice.html`. |
| "Nothing was heard in this meeting yet" | No transcript reached Corebot. Check the mic, and that the transcript appears in the log. |
| Notes weren't saved | Check **Save notes when a meeting ends**, or press **Save notes**. Files are in `data/meetings/`. |

## Pop out and screen

| Symptom | Fix |
|---|---|
| No Pop out button | Your browser doesn't support Document Picture-in-Picture. Use Chrome or Edge. |
| It doesn't pop out by itself when I switch tabs | Chrome only does that during a live call, and may ask permission first. Use the button. |
| Screen sharing unticks itself | You stopped sharing from the browser bar, or the window you shared closed. Tick it again. |

## Data

| Symptom | Fix |
|---|---|
| `CHECK constraint failed: role IN ('user', 'assistant')` | An old database. Restart Corebot with the current code: it upgrades the database on start. |
| Start completely fresh | Stop Corebot, move `data/` somewhere safe or delete it, start again. |
| Corebot remembers something wrong | Open **Memory** and press **Forget** next to it, or just tell Corebot it's wrong. |
| It doesn't remember something from long ago | Ask about it directly ("what did I say about…"), so it searches. Check the Memory panel's summary. |
| Replies got slower as history grew | Lower `COREBOT_HISTORY_CHARS`, for example to `40000`: add it under `EnvironmentVariables` in `deploy/install.sh` and run the script again. Or clear old conversations. |
| `no such table: turns_fts` or other errors after upgrading | Restart Corebot: it upgrades the database on start. Your backup from before is safe to restore. |
