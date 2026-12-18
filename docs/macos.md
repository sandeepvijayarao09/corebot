# The Mac app

Corebot for Mac is a native SwiftUI app. It runs on its own, with no server, Node.js or Python:
it calls the `claude` CLI directly and keeps your history in a SQLite database on your Mac.

- **The bubble** floats over every app and desktop, including full-screen apps. Click it to open
  the conversation below it, drag it anywhere (it remembers where you left it), and press
  **Call** to talk hands-free. You can talk over Corebot to interrupt it.
- **The menu bar** (✦) opens the bubble, the full window, a call, Settings and Quit.
- **The full window** has Personal and Meeting modes, attachments (button or drag and drop),
  screen sharing, parallel drafts and the Memory panel.
- **Use this Mac** (the ⌘-click button, or Settings) lets Corebot do things on your Mac when you
  ask, by voice or typing. See [Using your Mac](#using-your-mac).
- **Settings** (⌘,) holds the appearance (System, Light or Dark), the voice, parallel drafts,
  saving meeting notes automatically, and opening at login.

It needs macOS 26 or later, on Apple silicon or Intel.

## Install

1. Install [Claude Code](https://claude.com/claude-code) and sign in once in Terminal:

   ```bash
   claude auth login
   ```

2. Open `Corebot-2.2.0.dmg` from the
   [GitHub release](https://github.com/sandeepvijayarao09/corebot/releases) and drag Corebot to
   Applications.
3. Open Corebot. It lives in the menu bar and the bubble, not the Dock.

The first time you call, macOS asks to let Corebot use the microphone and speech recognition.
Screen sharing asks for Screen & System Audio Recording the first time you turn it on. You can
change all three later in System Settings → Privacy & Security.

To build it yourself instead, see [Building and releasing](#building-and-releasing).

## Using your Mac

Turn on **Use this Mac** and ask for things in plain words: "open my Downloads folder", "turn
the volume down to 20", "text Sam that I'm running late", "find flights to Austin in Safari",
"dim the screen and play music". Corebot opens apps and pages, clicks, types, presses
shortcuts, scrolls, and changes volume, brightness, Wi-Fi and media. It can also run your
Shortcuts, which covers anything Shortcuts can do, such as setting a Focus.

The first time, macOS asks you to allow Corebot under **Privacy & Security → Accessibility**.

**How it works.** Corebot reads the front window through the macOS accessibility tree and
gives Claude a short numbered list of what's there: `[4] button “Send”`, `[2] text field
“Message: hi”`. Claude answers with steps ("click 2, type this, press return"), Corebot does them
all at once on the Mac, then reads the window again so Claude sees the result in the same
round. A simple task takes one round to Claude, about 5 to 7 seconds in testing. While it
works, the bubble shows each step ("Clicking “Send”…").

**Stopping it.** Press the stop button (or Esc in the window). In a call, just say "stop", or
say a new instruction and Corebot switches to it.

**Privacy.** What leaves your Mac for each step is that short text list, not video:

- Card numbers, social security numbers, one-time codes, API keys and tokens (OpenAI,
  Anthropic, GitHub, AWS, Slack, Google, JWTs, long hex secrets) and anything after
  "password:" or "pin:" are masked before anything is sent.
- Password fields are never read, and Corebot never types into them. Password apps
  (1Password, Passwords, Keychain Access and others) and private or incognito browser windows
  aren't read at all. Add your own apps under Settings → **Never read these apps**.
- A screenshot is sent only when you've turned on **Screen**. It's taken at screen size,
  leaves out Corebot's own windows, and is deleted as soon as the reply is done.
- Nothing is recorded. Your conversation is saved on your Mac as usual; the steps aren't.

**It asks first.** Corebot won't press a button that says Send, Delete, Buy, Pay, Submit,
Post, Accept and similar, press Return while such a button is on screen, use shortcuts that
send or delete (⌘Return, ⌘⌫, ⇧⌘⌫, ⇧⌘D), turn Wi-Fi off, or run a shortcut you didn't name,
until you say yes. One yes covers that one action.

## Usage

Settings → **Usage** shows today and the last 30 days: replies, tokens, how much came from
Claude's cache, and what the same tokens would cost on the API. On a Claude plan they count
toward your plan's limits instead of being billed. The numbers are kept in `usage.json` in your
data folder. In testing, a Mac task ("open Calculator and work out 23 × 19") took 2 calls and
7,600 prompt tokens, 84% from the cache: about $0.016 at API prices.

## Where your data lives

| What | Where |
|---|---|
| History, facts, summaries, meeting notes | `~/Library/Application Support/Corebot/corebot.db` |
| Saved meeting notes as Markdown | `~/Library/Application Support/Corebot/meetings/` |
| The latest attachments and screenshot | `~/Library/Application Support/Corebot/uploads/` |
| Usage per day | `~/Library/Application Support/Corebot/usage.json` |
| Settings | the app's defaults (`io.github.sandeepvijayarao09.corebot`) |

It's the same database layout as the web server's `data/corebot.db`, so you can copy one over
the other (quit both first). Set `COREBOT_DATA_DIR` to use another folder. As with the web
pages, each message goes to Anthropic through the `claude` CLI, and nothing else leaves your Mac.
See [privacy-and-security.md](privacy-and-security.md).

## How it fits together

```
macos/
  Sources/CorebotCore/   the engine, no UI: prompts, tools, memory, the claude CLI
    BotEngine.swift        prompt -> Claude -> tools -> reply -> save -> summarize
    ClaudeClient.swift     runs `claude -p` and reads back a structured reply
    MemoryStore.swift      SQLite + FTS5: history, search, summaries, facts, notes
    Tools.swift            calculator and current time
    DeviceControl.swift    Mac actions, the screen map, privacy masking, ask-first rules
    EchoFilter.swift       tells your voice from Corebot's (same rules as echo.js)
  Sources/CorebotApp/    the app: bubble panel, window, menu bar, Settings, speech, screen
  Tests/                 unit tests for both, an accessibility audit, opt-in live tests
  Resources/             Info.plist, entitlements, privacy manifest, app icon
  scripts/               build, package, notarize and verify
```

The prompts come from the repo's `prompts/` folder, copied into the app when it's built.

## Building and releasing

You need Xcode 26 or later.

| Step | Command |
|---|---|
| Run the tests | `swift test --package-path macos` |
| Run the live tests (uses your Claude login) | `COREBOT_LIVE=1 swift test --package-path macos --filter Live` |
| Build `macos/dist/Corebot.app` | `macos/scripts/build-app.sh` |
| Build and install in `~/Applications` | `macos/install-app.sh` |
| Pack `macos/dist/Corebot-<version>.dmg` | `macos/scripts/make-dmg.sh` |
| Notarize and staple the disk image | `macos/scripts/notarize.sh` |
| Check the app or disk image against Apple's rules | `macos/scripts/verify-app.sh [--release] [path]` |

`build-app.sh` makes a universal (Apple silicon and Intel) release build and signs it with the
hardened runtime, using the first **Developer ID Application** certificate in your keychain (or
`COREBOT_SIGN_IDENTITY`). Without one it signs ad hoc, which runs only on your own Mac.

Notarization needs a one-time keychain profile, made with an app-specific password from
[account.apple.com](https://account.apple.com):

```bash
xcrun notarytool store-credentials corebot-notary --apple-id <your Apple ID> --team-id <your team ID>
```

A release, start to finish:

```bash
macos/scripts/build-app.sh && macos/scripts/make-dmg.sh && macos/scripts/notarize.sh && macos/scripts/verify-app.sh --release macos/dist/Corebot-2.2.0.dmg
```

Then attach the `.dmg` to the GitHub release.

## Apple's rules, and how they're checked

`verify-app.sh` checks the built app or disk image; the tests cover the rest.

| Rule | Checked by |
|---|---|
| Signed with a Developer ID Application certificate, with a secure timestamp | `verify-app.sh` |
| Hardened runtime on, no debugging entitlement | `verify-app.sh` |
| Microphone entitlement, which the hardened runtime needs to record | `verify-app.sh` |
| A clear reason for each permission (microphone, speech, screen) | `verify-app.sh` |
| Notarized and stapled, so Gatekeeper opens it offline without a warning | `verify-app.sh --release` |
| Universal binary whose minimum macOS matches `Info.plist` | `verify-app.sh` |
| Version, build number, category, copyright and app icon in the bundle | `verify-app.sh` |
| Privacy manifest declaring no tracking and why it reads its own settings | `verify-app.sh` |
| Only system libraries; nothing loaded from outside the app | `verify-app.sh` |
| Every icon-only button has a VoiceOver name; the bubble is a named button | `AccessibilityTests` |
| Respects Reduce Motion | the bubble skips its zoom and scale animations |
| Every view draws in every call state and in light, dark and system appearance | `AccessibilityTests` |
| Standard Settings window (⌘,), About, and Quit (⌘Q) | the menu bar menu |
| Opening at login only when you turn it on, through macOS's login items | Settings |

The Mac App Store isn't an option for now: its sandbox doesn't let apps run the `claude` CLI.
