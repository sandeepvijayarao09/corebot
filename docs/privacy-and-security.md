# Privacy and security

## What leaves your computer

| Data | Goes to | When |
|---|---|---|
| Each message (typed, or the text of what you said) | Anthropic, via the `claude` CLI | Every reply |
| The recent conversation (up to 120,000 characters), its summary, your saved facts, and in Personal mode your recent meeting notes | Anthropic, as part of the prompt | Every reply |
| The same prompt again, once for each draft | Anthropic | Only with **Think in parallel** |
| Older conversation, to be summarized | Anthropic | Now and then, as a conversation grows |
| Search results from your past conversations | Anthropic | When Claude uses `recall` |
| Attachments and screenshots | Anthropic, read by Claude | Only on messages that include them, or every message while the bubble's **Screen** is on |
| A text list of the front window's buttons, fields and text, with card numbers, SSNs and one-time codes masked (never password fields or password apps) | Anthropic | Mac app, only with **Use this Mac** on, at each step of a task; a screenshot too only while **Screen** is on |
| Meeting transcript | Anthropic | After each pause in a meeting, and when notes are written |
| Web search queries | Anthropic's web search | When Claude decides to search |
| Your voice audio | Google, through Chrome's speech service, on the voice page. Apple, through its speech recognition (as with Dictation), in the desktop bubble. | While listening |

Nothing else is sent anywhere. The pages load no external scripts, fonts or trackers.
Replies are spoken by the voice you pick; Google voices send the reply text to Google to be spoken.

How Anthropic handles your messages depends on your Claude plan or API terms.

## What's stored, and where

Everything is in the `data/` folder next to the code:

| File | Contains |
|---|---|
| `data/corebot.db` | Every conversation turn (kept for good), a search index of them, conversation summaries, facts about you, meeting notes. Plain SQLite, not encrypted. |
| `data/meetings/*.md` | Full meeting notes and transcripts |
| `data/uploads/` | The most recent attachments and screenshots (overwritten by later ones) |
| `data/server.log` | Service start-up lines and errors; no message contents |

Use the **Memory** panel on the voice page to delete facts or a whole conversation (with its
summary and search entries). To delete everything, stop Corebot and delete `data/`. Anyone who can read your user folder can read these files.

## Protections

- **Only your computer can use it.** The server listens on `127.0.0.1` and rejects any request
  whose `Host` or `Origin` isn't local. A website open in another tab can't talk to Corebot or
  read your history.
- **Claude can read only what you attach.** File access is switched on only for messages with
  attachments, and only for those exact files.
- **No running code.** The calculator never evaluates code, and Claude has no shell.
- **Your Claude Code setup isn't used.** Corebot runs the CLI without your settings, hooks or MCP
  servers, so a reply can't trigger any of them.
- **Uploads are checked by type.** Only images, PDFs and plain text are saved; anything else is
  dropped.
- **Untrusted text stays text.** Model replies and transcripts are inserted as text, never HTML.

## Meetings and consent

Meeting mode transcribes everyone your microphone can hear. Tell people before you use it, and
follow your company's rules and local law. Some places require everyone's consent to record or
transcribe a conversation.

## Team deployments

On a server, `data/` holds every user's history in one database, and anyone with server access
can read it. Identity comes from your sign-in proxy's header, so the proxy must be the only way
to reach Corebot. Use a company API key, not a personal Claude login. Details in
[deploy.md](deploy.md).

## Known limits

- The database and files aren't encrypted at rest. Use full-disk encryption (FileVault on a Mac).
- There's no per-user rate limit in team mode. Set a spend limit on the API key.
