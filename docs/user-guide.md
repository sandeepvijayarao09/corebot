# User guide

Corebot has two pages and a terminal mode. Most of the time you'll use the **voice page** at
http://127.0.0.1:8787/voice. Use Chrome: it has the best speech support and is the only browser
that can pop the panel out over other apps.

- [The voice page](#the-voice-page)
- [Personal mode](#personal-mode)
- [Meeting mode](#meeting-mode)
- [Meeting notes](#meeting-notes)
- [Typing and attachments](#typing-and-attachments)
- [Pop out](#pop-out)
- [Letting Corebot see your screen](#letting-corebot-see-your-screen)
- [Thinking in parallel](#thinking-in-parallel)
- [The desktop bubble](#the-desktop-bubble)
- [Voices and speech](#voices-and-speech)
- [The text chat page and the terminal](#the-text-chat-page-and-the-terminal)
- [What Corebot remembers](#what-corebot-remembers) and [the Memory panel](#the-memory-panel)
- [Keyboard](#keyboard)

## The voice page

The panel has, from top to bottom:

1. the **Personal | Meeting** switch,
2. the **avatar**, which you tap to start, with a status line under it,
3. **Disconnect** (or **Stop listening**) while something is live, and **Save notes** after a meeting,
4. the **log**: what you said, what Corebot said, the meeting transcript and notes,
5. the **message box**, with a paperclip for attachments.

Below the panel are the settings: save notes automatically, voice, theme, screen sharing,
thinking in parallel, Pop out, and Memory.
Your choices are remembered in this browser.

The avatar's glow tells you what's happening:

| Glow | Meaning |
|---|---|
| Grey | Idle |
| Green | Listening to you (Personal) |
| Amber | Thinking |
| Blue | Speaking |
| Purple | Listening to a meeting |

## Personal mode

Your companion. Pick **Personal** and tap the avatar.

- Corebot greets you in a sentence. If it knows something relevant, it brings it up, for
  example a meeting you just had.
- Then it's a hands-free conversation: you talk, it answers out loud, and it listens again. Pause
  as long as you like; it waits.
- To cut it off while it's talking, tap the avatar.
- To end, press **Disconnect** or Esc.

Personal mode is **one ongoing conversation** that carries over between calls and days, whether
you speak or type. It also knows your **five most recent saved meetings**, so you can ask things
like "what do I owe people this week?" or "what did we decide about the launch?".

## Meeting mode

For in-person and online meetings. Pick **Meeting** and tap the avatar.

- Corebot **never speaks** in this mode.
- It shows a live transcript, then decides after each pause in the conversation whether to write
  a private **note** (purple). It writes one when:
  - someone says "Corebot", or you clearly ask it something,
  - a question comes up that it can answer with a fact, number or definition,
  - a decision, deadline or action item for you is agreed. Other people's tasks may or may not get
    a note in the moment, but they always end up in the saved meeting notes.
- Otherwise it stays silent, which is most of the time. Small talk and goodbyes get nothing.
- You can type to it during the meeting. Typed questions are about this meeting ("what did Maria
  agree to?").
- Press **Stop listening** to finish.

**What it can hear:** whatever reaches your microphone. In a room, that's everyone. On a video
call with headphones, it only hears you; use speakers if you want it to follow the whole call.

**Tell people** before you use it. Recording or transcribing others without consent is illegal
in some places.

## Meeting notes

When you stop listening, Corebot writes the notes, as long as **Save notes when a meeting ends**
is on (it is by default). You can also press **Save notes** at any time.

The notes appear in the log with a **download** link, and are saved as Markdown in
`data/meetings/`, named after the meeting's start time:

```markdown
# Meeting notes, 2026-11-28 22:56

## Summary
- The beta moves to December 10th because QA needs another week.

## Decisions
- Beta date: December 10th.

## Action items
- [ ] Maria: update the release notes, by Thursday

## Transcript
[22:56] I think we push the beta to December 10th because QA needs another week…
[22:56] Corebot: Decision: beta pushed to Dec 10 so QA gets one more week.
```

There's also an **Open questions** section when any came up. Sections that would be empty are left out. The notes only include what was said. Saved notes
also feed **Personal mode**, so your companion knows what happened.

## Typing and attachments

The message box works in both modes, and also when nothing is live.

- **Enter** sends; **Shift+Enter** adds a new line.
- Attach with the paperclip, **paste** an image (for example a screenshot), or **drag and drop**
  onto the panel.
- Allowed: images (PNG, JPEG, WebP, GIF), PDFs, and text files (`.txt`, `.md`, `.csv`).
  Up to 5 files per message, 5 MB each. You can send files with no text.
- Typed replies are **shown, not spoken**, even during a call.

Where a typed message goes:

| Mode | Goes to |
|---|---|
| Personal | Your ongoing personal conversation |
| Meeting, during or after a meeting | The latest meeting since you opened the page, so you can ask about it |
| Meeting, before you've started one | Your personal conversation |

## Pop out

Press **Pop out** and the whole panel moves into a small window that stays on top of every app:
the switch, a small avatar, Disconnect, the log and the message box. Everything works inside it.
Close the window and the panel goes back to the page; a call or meeting keeps going.

During a call, Chrome may also pop it out by itself when you switch tabs. The first time, Chrome
may ask whether to allow automatic picture-in-picture for this site. If it never happens on its
own, use the button.

Pop out needs Chrome or Edge. Safari doesn't support it.

## Letting Corebot see your screen

Tick **Let Corebot see my screen** and choose a screen, window or tab. From then on, every
message you send, spoken or typed, includes a fresh screenshot, so you can ask "what's this
error?" or "summarize this page". Untick it, or use the browser's Stop sharing bar, to stop.

## Thinking in parallel

Tick **Think in parallel** (on the text chat page: **parallel**) for questions worth more
thought. Each reply then works like this:

1. Three drafts are written **at the same time**, each by its own Claude call. They all see
   the same conversation history, facts and summary, but each takes a different angle:
   practical, skeptical (looking for mistakes) and alternative (looking for a better option).
2. A final pass reads the three drafts, keeps what's right, fixes what's wrong, and gives you
   one reply. It can use the calculator, the clock and `recall` to settle disagreements.

Under the reply, **merged from 3 parallel drafts** opens to show the drafts. Only your message
and the final reply are saved to your history.

It costs about four times as much of your Claude usage and takes longer: around 8–15 seconds
instead of 3–5. Meeting mode and the greeting never use it. Your choice is remembered in this
browser.

## The desktop bubble

A round Corebot avatar that floats over every app, including full-screen ones and on every
desktop, like a chat head. It's a small desktop app in `desktop/` that needs
[Node.js](https://nodejs.org) and a running Corebot server.

Set it up once:

```bash
cd desktop && npm install && ./install-app.sh
```

That adds **Corebot Bubble** to your Applications folder. It never starts by itself: open it from
Spotlight, Launchpad or Finder when you want it, and close it with **✕**. Opening it again while
it's running opens the conversation. (`npm start` in `desktop/` runs it without installing.)

- **Click** the avatar to open the conversation below it, and click again to shrink it back.
- **Drag** the avatar to move it anywhere. It stays on screen when it opens near an edge.
- **Type** in the box at the bottom. It's the same conversation as Personal mode, so messages
  from the voice page show up here too, and a red dot appears on the avatar when a new reply
  arrives while it's shut.
- **Open** opens the full voice page in your browser; **✕** closes the bubble. Esc shrinks it.
- If Corebot isn't running, the bubble turns grey and says "offline", and reconnects by itself.

### Calls in the bubble

Open the bubble and press **Call**. Corebot greets you, then you talk hands-free: it listens,
replies out loud, and listens again, like Personal mode on the voice page. The avatar glows green
while it listens, amber while it thinks and blue while it speaks, and what it's hearing appears
in grey above the message box.

While the call is on, the popped-out bubble shows the **call view**: what you said at the top,
Corebot's reply in large type in the middle, and a glow at the bottom that's green while it
listens, amber while it thinks and blue while it speaks. The controls along the bottom:

| Button | Does |
|---|---|
| Screen (monitor icon) | Turns screen pictures on or off for every message (green when on) |
| Chat (speech bubble) | Switches to the full chat with the message box, to type or scroll back. **Call view** in the header switches back |
| Microphone (middle) | Mutes and unmutes your microphone. Red and grey ring when muted |
| Speaker | Mutes Corebot's voice; replies still appear on screen and it keeps listening |
| Red ✕ | Hangs up |

**Interrupt** by just talking while it speaks: it stops and listens to you. It hears its own
voice from the speakers too, so it ignores words that match what it's saying; "stop" or "wait"
always interrupts. Headphones make this most reliable.

**Hang up** any time with the red **✕** on the avatar, which stays there even when you shrink
the bubble, or the **Hang up** button in the panel.

The first time you call, macOS asks whether **Corebot Bubble** may use the microphone and speech
recognition. Allow both. If you said no, turn them on in System Settings → Privacy & Security →
Microphone and → Speech Recognition, then call again.

The bubble hears you with **Apple's speech recognition**, the same service as Dictation (the
browser's speech recognition doesn't work inside desktop apps). Replies are spoken with a voice
installed on your Mac: Samantha, or the one you pick on the voice page.

### Letting the bubble see your screen

Press **Screen: off** in the bubble's panel to switch it on. From then on, every message, typed
or spoken, takes a fresh picture of the screen the bubble is on and sends it along. The bubble
itself is left out of the picture. This is separate from screen sharing on the voice page: the
bubble takes its own pictures.

macOS has to allow it once: System Settings → Privacy & Security → **Screen & System Audio
Recording** → turn on **Corebot Bubble**, then close and reopen the bubble. Until then, the
bubble says it isn't allowed and switches Screen back off.

Attachments and Meeting mode stay on the voice page. You can also open
http://127.0.0.1:8787/bubble in any browser tab to see the same view, without calls.

## Voices and speech

- **Voice:** the dropdown lists every English voice Chrome offers, including Google's online
  voices. The default is Google US English. Picking one plays a short preview.
- **Listening:** Chrome turns your speech into text with its online speech service.

## Light and dark theme

**Theme** in the settings picks **System** (the default: light or dark, following your
computer), **Light** or **Dark**. The text chat page and a popped-out panel use the same choice,
and other open Corebot pages switch at once. The desktop bubble keeps its own storage, so it
follows your computer's setting.

## The text chat page and the terminal

- **http://127.0.0.1:8787** is a plain text chat. It's its own conversation, separate from
  Personal mode, and it doesn't take attachments.
- **`uv run python -m corebot`** chats in the terminal. Commands: `/facts` lists what Corebot
  remembers about you, `/forget` deletes those facts, `/quit` exits.

## What Corebot remembers

Everything. Your conversations are kept for good, and Corebot uses as much as it can:

- **Recent conversation:** the latest messages, up to about 30,000 words' worth, go with every
  reply.
- **Older conversation:** condensed into a summary in the background, so it remembers the
  gist of conversations from weeks ago.
- **Anything you've ever said:** when you mention something from before ("what was the name of
  that hotel?"), Corebot searches all your past conversations and meetings.
- **Facts about you:** things like "is vegetarian" are used everywhere. When something changes
  ("I moved to Denver"), it updates them.

The log shows your conversation when you open the page. Press **Show earlier** at the top to
scroll back, all the way to the beginning.

### The Memory panel

Press **Memory** under the panel to see:

- how many messages Corebot has, and since when,
- every fact it knows about you, each with **Forget**,
- the summary of the older part of this conversation,
- your saved meeting notes.

From there you can **Forget all facts** or **Clear this conversation**. Clearing deletes the
whole conversation, its summary and its search entries, and can't be undone.

Where it's all kept: `data/corebot.db`, plus `data/meetings/` for meeting notes and
`data/uploads/` for the latest attachments. How it works in detail:
[memory.md](memory.md).

## Keyboard

| Key | Does |
|---|---|
| Enter | Send the message |
| Shift+Enter | New line |
| Esc | Hang up the call or stop listening to the meeting |
