# J.A.R.V.I.S. for Mac

A voice assistant for your Mac with a full-screen dashboard. Say "Hey Jarvis", ask for something, and it answers out loud. It runs on free tiers, so you don't need to pay for anything.

**It can:**

- Send iMessages, WhatsApp messages and emails. It asks before sending, unless you say "just send it".
- Read your texts, email, calendar, reminders and notifications
- Add tasks, reminders and calendar events
- Search the web and check the weather
- Open apps, websites and files, and control Spotify or Apple Music
- Remember things about you
- Listen and answer in the language you choose

It can't write code, build apps or work in the background.

## What you need

This list is for the Mac. On Windows, see [Set it up on Windows](#set-it-up-on-windows): the code has to be converted first.

- A Mac. It was built and tested on one Apple silicon MacBook Air running macOS 27; other Macs may need tweaks.
- A free [Google Gemini API key](https://aistudio.google.com/apikey) (no card needed)
- Optional: a free [Fish Audio](https://fish.audio) key for a better voice. Without one, JARVIS uses a voice built into your Mac.
- Optional: Google Chrome, which shows the dashboard in its own window. Without it, the dashboard opens in your default browser.

## Set it up on a Mac

**1. Download it.** Put it somewhere it can stay, because the app remembers the folder.

```bash
git clone https://github.com/sdatta25/jarvis-mac.git ~/jarvis-mac
```

**2. Run the installer.** It asks for your keys and saves them in a file called `.env` on your Mac.

```bash
cd ~/jarvis-mac && ./install.sh
```

**3. Give it permission.** Click **OK** or **Allow** on each pop-up. Two permissions have to be switched on by hand, and the script opens the right settings page for each.

```bash
cd ~/jarvis-mac && ./setup_permissions.sh
```

**4. Quit Terminal (⌘Q), then open Jarvis** from Spotlight (⌘Space, type "Jarvis"). The first start takes a little longer. Drag it to your Dock to keep it there.

For email, your account has to be added in the Mac's Mail app. For WhatsApp, you need the WhatsApp desktop app.

## Set it up on Windows

**The code in this repo only runs on a Mac.** It uses Mac-only parts, such as AppleScript, the Messages app and Mac voices, so it won't start on Windows as it is. The steps below mirror the Mac setup, with one extra step: having an AI coding tool, such as Claude Code, convert those parts. This conversion hasn't been tested, so expect some back and forth.

You need Windows 10 or 11, a free [Gemini API key](https://aistudio.google.com/apikey) and, optionally, a [Fish Audio](https://fish.audio) key.

**1. Download it.** Open PowerShell and install Git and uv, which runs JARVIS and its Python:

```powershell
winget install --id Git.Git -e
winget install --id astral-sh.uv -e
```

Close PowerShell, open it again, then run:

```powershell
git clone https://github.com/sdatta25/jarvis-mac.git "$HOME\jarvis"
```

**2. Add your keys.** This replaces `install.sh`. Paste your Gemini key after `GEMINI_API_KEY=`, add your Fish Audio key if you have one, and save.

```powershell
cd "$HOME\jarvis"
Copy-Item .env.example .env
Copy-Item hud_data.example.json hud_data.json
notepad .env
```

**3. Convert the Mac-only parts.** Open the `jarvis` folder in your AI coding tool and paste this:

```text
Make this Mac voice assistant run on Windows 10/11. Read README.md and all the code first.
Never print, upload or commit my .env file.

Keep the same: the dashboard (hud.html), wake word, Gemini, Fish Audio, languages, memory,
and asking me before anything is sent.

Replace the Mac-only parts:
- pyobjc-framework-Contacts: install it only on macOS. Keep contacts in a local contacts.json
  that git ignores.
- say, afplay and the volume control: use Windows voices, audio playback and volume.
- AppleScript for email, calendar and reminders: use Outlook if I have it. Otherwise ask me
  what I use.
- WhatsApp: open the chat in the Windows WhatsApp app with the message filled in, then press
  Enter only if WhatsApp is the window in front.
- iMessage: Windows can't send or read iMessages, so remove those tools and the Texts panel.
- Notifications, battery, file search, opening apps and music controls: use the Windows versions.
- Date formats like %-I don't work on Windows. Replace them.
- install.sh, setup_permissions.sh and Jarvis.app: write install.ps1 and make a Start menu
  shortcut called Jarvis.

Tell the assistant's own instructions in jarvis.py which tools exist on Windows, so it never
claims to do something it can't. Test each part, and tell me what you couldn't test.
```

**4. Give it permission.** In **Settings > Privacy & security > Microphone**, turn on microphone access and **Let desktop apps access your microphone**.

**5. Start it.** Open Jarvis from the Start menu if the conversion made a shortcut, or run:

```powershell
cd "$HOME\jarvis"
uv run jarvis.py
```

### What to expect on Windows

| Feature | On Windows |
|---|---|
| Dashboard, wake word, typing, languages, memory, web search, weather | Same code, once step 3 has it starting |
| Voice | Fish Audio works the same way. The free backup needs a Windows voice. |
| WhatsApp, opening apps and files, battery, music, notifications | Needs converting in step 3 |
| Email, calendar, reminders | Needs converting, and depends on which apps you use |
| iMessage | Not possible |

## Using it

| Do this | What happens |
|---|---|
| Say "Hey Jarvis, what's the weather?" | It wakes up and answers. "Jarvis" alone also works in a quiet room. |
| Press Space or click the circle | It listens without the wake word |
| Type in the box | It answers in text and out loud |
| Say "Jarvis" while it talks, or press Esc | It stops |
| Say "go offline" | It sleeps until you say "Jarvis" again |
| Right-click its Dock icon and choose Quit | It shuts down |

Try: "text Alex I'm running late", "what's on my calendar tomorrow", "add a task: finish my essay", "my home city is Chicago".

## Languages

Pick a language from the **LANGUAGE** menu under the clock, or say "Jarvis, speak Spanish".

- **A specific language** is the most accurate. JARVIS expects you to speak it and always answers in it. Choose **Other…** to type one that isn't listed.
- **Auto** answers in whatever language you just used. It has to guess what it's hearing, so list the languages you speak in `.env`, like `SPOKEN_LANGUAGES=English, Hindi`.

Say the name "Jarvis" the English way in every language. How natural it sounds depends on the voice: Fish Audio covers many languages, while the Mac's own voices cover fewer. If your Mac has no voice for a language, the answer still shows on screen.

## Make it yours

- **`hud_data.json`**: your focus, tasks, projects, goal, and an "about" paragraph JARVIS reads. The dashboard updates when you save.
- **`.env`**: your keys, what it calls you, voice and sensitivity. Restart JARVIS after changing it.

## Privacy

- Your keys, dashboard data and memories stay in files on your Mac. Git ignores them, so they won't be uploaded if you push your own copy.
- **Google Gemini gets** your voice clips, what you type, and the information JARVIS uses to answer. That includes your dashboard, memories, calendar, reminders, and previews of recent texts, emails and notifications. On Gemini's free tier, Google may use this to improve its products.
- **Fish Audio gets** the text JARVIS says out loud, if you use it.
- The "Hey Jarvis" detector runs on your Mac. When it thinks it heard its name, a short clip goes to Gemini to check.
- Full Disk Access is optional. It's only needed to show texts and notifications, but it lets anything you run in Terminal read all your files.

## If something goes wrong

Open the minimized Terminal window. It shows what JARVIS heard and any errors.

| Problem | Fix |
|---|---|
| It doesn't wake up | Say the full "Hey Jarvis". Still nothing? Lower `WAKE_THRESHOLD` in `.env`, and check Microphone access for Terminal. |
| It picks up other people | Raise `VOICE_LOUDNESS` in `.env` to 3 |
| It misunderstands your language | Choose that language instead of Auto |
| WhatsApp opens but doesn't send | Turn on Terminal in Privacy & Security > Accessibility |
| Texts or notifications say "Full Disk Access" | Turn on Terminal in Privacy & Security > Full Disk Access, then quit Terminal and reopen Jarvis |
| Inbox is empty or errors | Add your email account in the Mail app |
| "I've hit the free usage limit" | Wait a minute. Gemini's free tier also has a daily limit. |
| You moved the folder | Run `./app/build_app.sh` again |

## Files

| File | What it does |
|---|---|
| `jarvis.py` | Microphone, wake word, Gemini, voice, dashboard server |
| `mac_actions.py` | Everything it can do on your Mac |
| `live_data.py` | Reads calendar, mail, texts, reminders, notifications |
| `language.py` | Language choice and backup voices |
| `hud.html` | The dashboard |

A personal fan project, not affiliated with Marvel, Google or Fish Audio.
