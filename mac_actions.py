"""
Things JARVIS can do on your Mac. Each tool is described to the brain in TOOLS and run by run_tool().

Messages, emails and WhatsApps are only sent after you say "yes" (or click SEND in the HUD):
see NEEDS_CONFIRMATION and the `confirm` callback.
"""

import json
import re
import subprocess
import time
import urllib.parse
from pathlib import Path
from typing import Callable

DATA_FILE = Path(__file__).resolve().parent / "hud_data.json"


# ---------------------------------------------------------------- helpers
def osa(script: str, *args: str, timeout: int = 30) -> str:
    """Run AppleScript. Values are passed as arguments (never pasted into the script) so quotes are safe."""
    r = subprocess.run(["osascript", "-e", script, *args], capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        err = r.stderr.strip()
        if "-1743" in err or "Not authorized" in err:
            err += " (macOS blocked this: allow it in System Settings > Privacy & Security > Automation)"
        if "-1719" in err or "assistive" in err.lower():
            err += " (allow Terminal in System Settings > Privacy & Security > Accessibility)"
        raise RuntimeError(err)
    return r.stdout.strip()


def digits_only(phone: str, default_cc: str) -> str:
    d = re.sub(r"\D", "", phone)
    if phone.strip().startswith("+"):
        return d
    if len(d) == 10 and default_cc:  # local number without country code
        return default_cc + d
    return d


# ---------------------------------------------------------------- actions
def find_contact(name: str) -> str:
    """Searches the Contacts database directly (fast, no app needed). Falls back to the Contacts app."""
    try:
        return _find_contact_db(name)
    except Exception:
        pass
    subprocess.run(["open", "-gja", "Contacts"])
    time.sleep(2)
    script = '''
on run argv
  set q to item 1 of argv
  set out to ""
  tell application "Contacts"
    set ppl to (every person whose name contains q)
    set n to 0
    repeat with p in ppl
      set n to n + 1
      if n > 5 then exit repeat
      set out to out & (name of p) & " |"
      repeat with ph in phones of p
        set out to out & " phone: " & (value of ph) & ";"
      end repeat
      repeat with em in emails of p
        set out to out & " email: " & (value of em) & ";"
      end repeat
      set out to out & linefeed
    end repeat
  end tell
  return out
end run'''
    return osa(script, name) or f"No contact found matching '{name}'."


_contacts_cache: dict = {"at": 0.0, "list": []}


def all_contacts() -> list[dict]:
    """Every contact with phones/emails, via Apple's Contacts framework (no app needed). Cached 10 min."""
    if time.time() - _contacts_cache["at"] < 600 and _contacts_cache["list"]:
        return _contacts_cache["list"]
    import Contacts as CN
    store = CN.CNContactStore.alloc().init()
    keys = [CN.CNContactGivenNameKey, CN.CNContactFamilyNameKey, CN.CNContactNicknameKey,
            CN.CNContactOrganizationNameKey, CN.CNContactPhoneNumbersKey, CN.CNContactEmailAddressesKey]
    req = CN.CNContactFetchRequest.alloc().initWithKeysToFetch_(keys)
    out = []

    def add(c, stop):
        first, last, nick, org = c.givenName(), c.familyName(), c.nickname(), c.organizationName()
        name = " ".join(x for x in (first, last) if x) or org
        if name:
            out.append({"name": name, "nick": nick or "", "org": org or "",
                        "phones": [p.value().stringValue() for p in c.phoneNumbers()],
                        "emails": [str(e.value()) for e in c.emailAddresses()]})

    ok, err = store.enumerateContactsWithFetchRequest_error_usingBlock_(req, None, add)
    if not ok:
        raise RuntimeError(f"Contacts access denied: {err}")
    _contacts_cache.update(at=time.time(), list=out)
    return out


def _find_contact_db(query: str) -> str:
    words = re.findall(r"\w+", query.lower())
    found = []
    for c in all_contacts():
        hay = f"{c['name']} {c['nick']} {c['org']}".lower()
        if words and all(w in hay for w in words) and (c["phones"] or c["emails"]):
            found.append(c)
    if not found:
        return f"No contact found matching '{query}'. Ask the user for the name as saved, or the number."
    return "\n".join(f"{c['name']}{' (' + c['nick'] + ')' if c['nick'] else ''} | " +
                     "; ".join([f"phone: {x}" for x in c["phones"]] + [f"email: {x}" for x in c["emails"]])
                     for c in found[:6])


SELF_WORDS = {"me", "myself", "self", "my number", "my phone", "my iphone", "mine"}


def my_handle() -> str:
    """The user's own iMessage address (most-used sending account in Messages)."""
    import sqlite3
    db = Path.home() / "Library/Messages/chat.db"
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    row = con.execute("SELECT account FROM message WHERE is_from_me = 1 AND account LIKE '_:%' "
                      "GROUP BY account ORDER BY COUNT(*) DESC LIMIT 1").fetchone()
    con.close()
    if not row:
        raise RuntimeError("Couldn't find your own iMessage address.")
    return row[0].split(":", 1)[1]      # "P:+1..." or "E:name@icloud.com"


def send_imessage(to: str, message: str) -> str:
    if to.strip().lower() in SELF_WORDS:
        to = my_handle()
    script = '''
on run argv
  set h to item 1 of argv
  set m to item 2 of argv
  tell application "Messages"
    set s to 1st account whose service type = iMessage
    send m to participant h of s
  end tell
end run'''
    osa(script, to, message)
    return f"iMessage sent to {to}."


def send_email(to: str, subject: str, body: str) -> str:
    script = '''
on run argv
  set t to item 1 of argv
  set s to item 2 of argv
  set b to item 3 of argv
  tell application "Mail"
    set msg to make new outgoing message with properties {subject:s, content:b & return, visible:false}
    tell msg to make new to recipient at end of to recipients with properties {address:t}
    send msg
  end tell
end run'''
    osa(script, to, subject, body, timeout=60)
    return f"Email sent to {to} from the Mail app."


def send_whatsapp(phone: str, message: str, default_cc: str) -> str:
    number = digits_only(phone, default_cc)
    if len(number) < 8:
        raise RuntimeError(f"'{phone}' doesn't look like a full phone number with country code.")
    url = f"whatsapp://send?phone={number}&text={urllib.parse.quote(message)}"
    subprocess.run(["open", url], check=True)
    time.sleep(3)  # let WhatsApp open the chat and fill in the text
    try:
        osa('tell application "WhatsApp" to activate\ndelay 0.6\ntell application "System Events" to key code 36')
    except RuntimeError:
        open_accessibility_settings()
        return ("WhatsApp is open with the message typed in, but macOS blocked pressing Enter, so it is NOT sent yet. "
                "Tell the user to press Enter in WhatsApp to send it, and to switch on Terminal in the Accessibility "
                "settings window that just opened so you can send by yourself next time.")
    return f"WhatsApp message sent to +{number}."


def open_accessibility_settings() -> None:
    subprocess.run(["open", "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"])


def open_app(name: str) -> str:
    r = subprocess.run(["open", "-a", name], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"Couldn't find an app called {name}.")
    return f"Opened {name}."


def open_url(url: str) -> str:
    if not re.match(r"^https?://", url):
        url = "https://" + url
    subprocess.run(["open", url], check=True)
    return f"Opened {url}."


def create_reminder(title: str, notes: str = "") -> str:
    script = '''
on run argv
  tell application "Reminders"
    make new reminder with properties {name:(item 1 of argv), body:(item 2 of argv)}
  end tell
end run'''
    osa(script, title, notes)
    return f"Reminder added: {title}."


def set_volume(level: int) -> str:
    level = max(0, min(100, int(level)))
    osa(f"set volume output volume {level}")
    return f"Volume set to {level} percent."


def update_dashboard(action: str, text: str) -> str:
    data = json.loads(DATA_FILE.read_text())
    tasks = data.setdefault("today", {}).setdefault("tasks", [])
    match = next((t for t in tasks if text.lower() in t.get("text", "").lower()), None)
    if action == "add_task":
        tasks.append({"text": text, "done": False})
        msg = f"Added task: {text}."
    elif action == "complete_task":
        if not match:
            return f"No task matching '{text}'."
        match["done"] = True
        msg = f"Marked done: {match['text']}."
    elif action == "remove_task":
        if not match:
            return f"No task matching '{text}'."
        tasks.remove(match)
        msg = f"Removed: {match['text']}."
    elif action == "set_focus":
        data["today"]["focus"] = text
        msg = f"Today's focus is now: {text}."
    else:
        return f"Unknown action {action}."
    DATA_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return msg


WX = {0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "overcast", 45: "foggy", 48: "foggy", 51: "light drizzle",
      53: "drizzle", 55: "heavy drizzle", 61: "light rain", 63: "rain", 65: "heavy rain", 71: "light snow", 73: "snow",
      75: "heavy snow", 80: "rain showers", 81: "rain showers", 82: "heavy showers", 95: "thunderstorms"}


def _geocode(city: str) -> tuple[float, float, str]:
    import requests
    r = requests.get("https://geocoding-api.open-meteo.com/v1/search", params={"name": city, "count": 1}, timeout=10)
    hits = r.json().get("results") or []
    if not hits:
        raise RuntimeError(f"Couldn't find a place called {city}.")
    h = hits[0]
    return h["latitude"], h["longitude"], ", ".join(x for x in (h.get("name"), h.get("admin1"), h.get("country")) if x)


def get_weather(city: str = "") -> str:
    import requests
    if city:
        lat, lon, name = _geocode(city)
    else:
        w = json.loads(DATA_FILE.read_text()).get("weather") or {}
        if w.get("lat") is None:
            return "No home city is set. Ask the user which city, then call set_home_city."
        lat, lon, name = w["lat"], w["lon"], w.get("name", "home")
    j = requests.get("https://api.open-meteo.com/v1/forecast", timeout=10, params={
        "latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": 2, "temperature_unit": "fahrenheit",
        "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code",
        "wind_speed_unit": "mph"}).json()
    c, d = j["current"], j["daily"]
    return (f"{name}: now {round(c['temperature_2m'])}°F (feels {round(c['apparent_temperature'])}°F), "
            f"{WX.get(c['weather_code'], 'mixed')}, wind {round(c['wind_speed_10m'])} mph. "
            f"Today high {round(d['temperature_2m_max'][0])}°F, low {round(d['temperature_2m_min'][0])}°F, "
            f"{d['precipitation_probability_max'][0]}% chance of rain. "
            f"Tomorrow {WX.get(d['weather_code'][1], 'mixed')}, high {round(d['temperature_2m_max'][1])}°F, "
            f"{d['precipitation_probability_max'][1]}% rain.")


def set_home_city(city: str) -> str:
    lat, lon, name = _geocode(city)
    data = json.loads(DATA_FILE.read_text())
    data["weather"] = {"lat": round(lat, 4), "lon": round(lon, 4), "unit": "fahrenheit", "name": name}
    DATA_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return f"Home city set to {name}. The HUD now shows its weather."


def calendar_events(days: int = 1) -> str:
    days = max(1, min(14, int(days)))
    script = f'''
set out to ""
set startD to current date
set hours of startD to 0
set minutes of startD to 0
set seconds of startD to 0
set endD to startD + ({days} * days)
tell application "Calendar"
  repeat with c in calendars
    set evs to (every event of c whose start date ≥ startD and start date < endD)
    repeat with e in evs
      set out to out & ((start date of e) as string) & " | " & (summary of e) & linefeed
    end repeat
  end repeat
end tell
return out'''
    out = osa(script, timeout=60)
    return out or f"No events in the next {days} day(s)."


def create_event(title: str, start: str, duration_minutes: int = 60) -> str:
    """start: 'YYYY-MM-DD HH:MM' in local time."""
    from datetime import datetime
    dt = datetime.strptime(start.strip(), "%Y-%m-%d %H:%M")
    script = '''
on run argv
  set t to item 1 of argv
  set d to current date
  set year of d to (item 2 of argv) as integer
  set month of d to (item 3 of argv) as integer
  set day of d to (item 4 of argv) as integer
  set hours of d to (item 5 of argv) as integer
  set minutes of d to (item 6 of argv) as integer
  set seconds of d to 0
  set e to d + ((item 7 of argv) as integer) * minutes
  tell application "Calendar"
    tell (first calendar whose writable is true)
      make new event with properties {summary:t, start date:d, end date:e}
    end tell
  end tell
end run'''
    osa(script, title, str(dt.year), str(dt.month), str(dt.day), str(dt.hour), str(dt.minute), str(int(duration_minutes)))
    return f"Added '{title}' on {dt.strftime('%A %B %d at %I:%M %p')}."


def media_control(action: str, app: str = "Spotify") -> str:
    app = "Spotify" if app.lower().startswith("spot") else "Music"
    cmd = {"play": "play", "pause": "pause", "toggle": "playpause", "next": "next track", "previous": "previous track"}[action]
    osa(f'tell application "{app}" to {cmd}')
    if action in ("play", "next", "previous", "toggle"):
        try:
            time.sleep(0.4)
            now = osa(f'tell application "{app}" to (name of current track) & " by " & (artist of current track)')
            return f"{app}: {action}. Now playing {now}."
        except Exception:
            pass
    return f"{app}: {action}."


def play_on_spotify(query: str) -> str:
    subprocess.run(["open", f"spotify:search:{urllib.parse.quote(query)}"], check=True)
    return f"Opened a Spotify search for {query}. (Spotify needs one click to start a specific song.)"


def find_files(query: str) -> str:
    r = subprocess.run(["mdfind", "-onlyin", str(Path.home()), f"kMDItemDisplayName == '*{query}*'c"],
                       capture_output=True, text=True, timeout=20)
    hits = [h for h in r.stdout.splitlines() if "/Library/" not in h and "/." not in h][:8]
    return "\n".join(hits) if hits else f"No files found matching {query}."


def open_file(path: str) -> str:
    p = Path(path).expanduser()
    if not p.exists():
        raise RuntimeError(f"{path} doesn't exist.")
    subprocess.run(["open", str(p)], check=True)
    return f"Opened {p.name}."


MEMORY_FILE = Path(__file__).resolve().parent / "memory.json"


def load_memory() -> list[str]:
    try:
        return json.loads(MEMORY_FILE.read_text())
    except Exception:
        return []


def remember(fact: str) -> str:
    mem = load_memory()
    if fact not in mem:
        mem.append(fact)
        MEMORY_FILE.write_text(json.dumps(mem, indent=2, ensure_ascii=False))
    return f"Remembered: {fact}"


def forget(fact: str) -> str:
    mem = load_memory()
    keep = [m for m in mem if fact.lower() not in m.lower()]
    MEMORY_FILE.write_text(json.dumps(keep, indent=2, ensure_ascii=False))
    return f"Forgot {len(mem) - len(keep)} memory item(s)."


def read_email(match: str) -> str:
    """Finds the newest inbox email whose sender or subject contains `match` and returns its text."""
    script = '''
on run argv
  set q to item 1 of argv
  tell application "Mail"
    set hits to (messages of inbox whose sender contains q or subject contains q)
    if (count of hits) is 0 then return ""
    set m to item 1 of hits
    set c to content of m
    if (length of c) > 2500 then set c to text 1 thru 2500 of c
    return "From: " & (sender of m) & linefeed & "Subject: " & (subject of m) & linefeed & "Date: " & ((date received of m) as string) & linefeed & linefeed & c
  end tell
end run'''
    out = osa(script, match, timeout=60)
    return out or f"No email found matching '{match}'."


def battery() -> str:
    return subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True).stdout.strip()


# ---------------------------------------------------------------- tool definitions for the brain
def _tool(name, description, props, required):
    return {
        "name": name,
        "description": description,
        "input_schema": {"type": "object", "properties": props, "required": required, "additionalProperties": False},
    }


S = {"type": "string"}

TOOLS = [
    _tool("find_contact",
          "Look up a person in the Mac's Contacts app by (part of) their name. Returns their phone numbers "
          "and email addresses. Use this before sending anything to someone given by name.",
          {"name": S}, ["name"]),
    _tool("send_imessage",
          "Send an iMessage/text from the user's Mac via the Messages app. `to` is a phone number (with "
          "country code if known) or an Apple ID email, or \"me\" to text the user themself. "
          "The user is asked to confirm before it sends unless they said to just send it.",
          {"to": S, "message": S}, ["to", "message"]),
    _tool("send_whatsapp",
          "Send a WhatsApp message through the WhatsApp desktop app. `phone` must be a phone number, "
          "ideally with country code. The user is asked to confirm before it sends.",
          {"phone": S, "message": S}, ["phone", "message"]),
    _tool("send_email",
          "Send an email from the Mac's Mail app. The user is asked to confirm before it sends.",
          {"to": S, "subject": S, "body": S}, ["to", "subject", "body"]),
    _tool("open_app", "Open a Mac app by name, e.g. Safari, Spotify, Notes, Visual Studio Code.",
          {"name": S}, ["name"]),
    _tool("open_url", "Open a website in the default browser.", {"url": S}, ["url"]),
    _tool("create_reminder", "Add a reminder to the Reminders app.",
          {"title": S, "notes": S}, ["title"]),
    _tool("set_volume", "Set the Mac's output volume, 0 to 100.",
          {"level": {"type": "integer"}}, ["level"]),
    _tool("update_dashboard",
          "Change the user's HUD dashboard: add_task, complete_task, remove_task (matched by text), "
          "or set_focus (today's main focus).",
          {"action": {"type": "string", "enum": ["add_task", "complete_task", "remove_task", "set_focus"]}, "text": S},
          ["action", "text"]),
    _tool("get_weather", "Current weather and forecast. Leave city empty for the user's home city.",
          {"city": S}, []),
    _tool("set_home_city", "Save the user's home city (used for weather and the HUD).", {"city": S}, ["city"]),
    _tool("calendar_events", "List the user's Calendar events from today for the next N days (1 = today only).",
          {"days": {"type": "integer"}}, []),
    _tool("create_event", "Add an event to the user's Calendar. start is local time as 'YYYY-MM-DD HH:MM'.",
          {"title": S, "start": S, "duration_minutes": {"type": "integer"}}, ["title", "start"]),
    _tool("media_control", "Control music playback in Spotify or Apple Music.",
          {"action": {"type": "string", "enum": ["play", "pause", "toggle", "next", "previous"]},
           "app": {"type": "string", "enum": ["Spotify", "Music"]}}, ["action"]),
    _tool("play_on_spotify", "Search Spotify for a song, artist or playlist.", {"query": S}, ["query"]),
    _tool("find_files", "Search the user's files by name (Spotlight). Returns paths.", {"query": S}, ["query"]),
    _tool("open_file", "Open a file or folder by its full path.", {"path": S}, ["path"]),
    _tool("battery", "Get the Mac's battery level and charging state.", {}, []),
    _tool("remember", "Save a lasting fact about the user (preferences, people, routine, goals) to memory.",
          {"fact": S}, ["fact"]),
    _tool("forget", "Delete memory items containing this text.", {"fact": S}, ["fact"]),
    _tool("read_imessages", "Read recent iMessages/texts, optionally only with one person (name or number).",
          {"person": S}, []),
    _tool("read_email", "Read the newest inbox email whose sender or subject contains the given text.",
          {"match": S}, ["match"]),
]

# What to show/say before a tool that sends something on the user's behalf
NEEDS_CONFIRMATION = {
    "send_imessage": lambda a: (f"iMessage to {a['to']}:\n“{a['message']}”", f"Text {a['to']}: {a['message']}"),
    "send_whatsapp": lambda a: (f"WhatsApp to {a['phone']}:\n“{a['message']}”", f"WhatsApp {a['phone']}: {a['message']}"),
    "send_email": lambda a: (f"Email to {a['to']}\nSubject: {a['subject']}\n\n{a['body']}",
                             f"Email {a['to']}, subject {a['subject']}"),
}


_recent_sends: dict = {}


def run_tool(name: str, args: dict, confirm: Callable[[str, str], object], default_cc: str) -> tuple[str, bool]:
    """Returns (result text, is_error). confirm() returns True (send), False (cancel) or the user's words."""
    try:
        if name in NEEDS_CONFIRMATION:
            key = name + json.dumps(args, sort_keys=True)
            if time.time() - _recent_sends.get(key, 0) < 180:
                return "This exact message was already sent a moment ago, so it was not sent again.", False
            shown, spoken = NEEDS_CONFIRMATION[name](args)
            verdict = confirm(shown, spoken)
            if isinstance(verdict, str):
                return (f"NOT sent. Instead of yes/no the user said: \u201c{verdict}\u201d. Do what they asked "
                        "(for example change the message and call the tool again).", False)
            if not verdict:
                return "The user cancelled. Nothing was sent.", False
        if name == "find_contact":
            return find_contact(args["name"]), False
        if name == "send_imessage":
            out = send_imessage(args["to"], args["message"])
            if "NOT sent" not in out:
                _recent_sends[name + json.dumps(args, sort_keys=True)] = time.time()
            return out, False
        if name == "send_whatsapp":
            out = send_whatsapp(args["phone"], args["message"], default_cc)
            if "NOT sent" not in out:
                _recent_sends[name + json.dumps(args, sort_keys=True)] = time.time()
            return out, False
        if name == "send_email":
            out = send_email(args["to"], args["subject"], args["body"])
            if "NOT sent" not in out:
                _recent_sends[name + json.dumps(args, sort_keys=True)] = time.time()
            return out, False
        if name == "open_app":
            return open_app(args["name"]), False
        if name == "open_url":
            return open_url(args["url"]), False
        if name == "create_reminder":
            return create_reminder(args["title"], args.get("notes", "")), False
        if name == "set_volume":
            return set_volume(args["level"]), False
        if name == "update_dashboard":
            return update_dashboard(args["action"], args["text"]), False
        if name == "get_weather":
            return get_weather(args.get("city", "")), False
        if name == "set_home_city":
            return set_home_city(args["city"]), False
        if name == "calendar_events":
            return calendar_events(args.get("days", 1)), False
        if name == "create_event":
            return create_event(args["title"], args["start"], args.get("duration_minutes", 60)), False
        if name == "media_control":
            return media_control(args["action"], args.get("app", "Spotify")), False
        if name == "play_on_spotify":
            return play_on_spotify(args["query"]), False
        if name == "find_files":
            return find_files(args["query"]), False
        if name == "open_file":
            return open_file(args["path"]), False
        if name == "battery":
            return battery(), False
        if name == "remember":
            return remember(args["fact"]), False
        if name == "forget":
            return forget(args["fact"]), False
        if name == "read_imessages":
            import live_data
            return live_data.recent_messages(args.get("person", "")), False
        if name == "read_email":
            return read_email(args["match"]), False
        return f"Unknown tool {name}.", True
    except Exception as e:
        return f"Failed: {e}", True
