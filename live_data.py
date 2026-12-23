"""
Live dashboard data, read from your Mac every few minutes:
calendar (today + tomorrow), unread Mail, open reminders, battery.
Nothing leaves the Mac here; the brain only sees it when you ask JARVIS something.
"""

import re
import subprocess
import time
from datetime import datetime

from mac_actions import osa

SEP = " ||| "


def _app_running(name: str) -> bool:
    return subprocess.run(["pgrep", "-x", name], capture_output=True).returncode == 0


def calendar(days: int = 2) -> list[dict]:
    script = f'''
set out to ""
set startD to current date
set endD to startD + ({days} * days)
set hours of endD to 0
set minutes of endD to 0
set seconds of endD to 0
tell application "Calendar"
  repeat with c in calendars
    try
      set evs to (every event of c whose start date < endD and end date > startD)
      repeat with e in evs
        set ad to "0"
        if allday event of e then set ad to "1"
        set out to out & ((start date of e) as «class isot» as string) & "{SEP}" & (summary of e) & "{SEP}" & ad & linefeed
      end repeat
    end try
  end repeat
end tell
return out'''
    events = []
    for line in osa(script, timeout=60).splitlines():
        parts = line.split(SEP)
        if len(parts) != 3:
            continue
        try:
            start = datetime.fromisoformat(parts[0])
        except ValueError:
            continue
        events.append({"start": start.isoformat(), "title": parts[1].strip(), "all_day": parts[2] == "1"})
    events.sort(key=lambda e: e["start"])
    for e in events:
        d = datetime.fromisoformat(e["start"])
        day = "Today" if d.date() == datetime.now().date() else d.strftime("%a")
        e["when"] = f"{day} · all day" if e["all_day"] else f"{day} · {d.strftime('%-I:%M %p')}"
    return events[:12]


def mail(limit: int = 6) -> dict:
    """Unread count + newest unread emails. Reads only the 15 newest per inbox, so it stays fast."""
    if not _app_running("Mail"):
        subprocess.run(["open", "-gja", "Mail"])  # start Mail hidden
        time.sleep(8)
    script = f'''
with timeout of 45 seconds
tell application "Mail"
  set out to (unread count of inbox as string) & linefeed
  repeat with a in accounts
    try
      set mb to mailbox "INBOX" of a
      repeat with i from 1 to 15
        set m to message i of mb
        if read status of m is false then set out to out & (sender of m) & "{SEP}" & (subject of m) & "{SEP}" & ((date received of m) as «class isot» as string) & linefeed
      end repeat
    end try
  end repeat
  return out
end tell
end timeout'''
    lines = osa(script, timeout=60).splitlines()
    unread = int(lines[0]) if lines and lines[0].strip().isdigit() else 0
    items = []
    for line in lines[1:]:
        parts = line.split(SEP)
        if len(parts) == 3:
            sender = re.sub(r"\s*<.*?>", "", parts[0]).strip().strip('"') or parts[0]
            items.append({"from": sender, "subject": parts[1].strip() or "(no subject)", "date": parts[2]})
    items.sort(key=lambda x: x["date"], reverse=True)
    return {"unread": unread, "latest": items[:limit]}


def reminders(limit: int = 8) -> list[dict]:
    script = f'''
set out to ""
tell application "Reminders"
  set rs to (reminders whose completed is false)
  set c to 0
  repeat with r in rs
    set dd to ""
    try
      set dd to ((due date of r) as «class isot» as string)
    end try
    set out to out & (name of r) & "{SEP}" & dd & linefeed
    set c to c + 1
    if c ≥ 30 then exit repeat
  end repeat
end tell
return out'''
    items = []
    for line in osa(script, timeout=60).splitlines():
        parts = line.split(SEP)
        if len(parts) != 2:
            continue
        due = parts[1].strip()
        when = ""
        if due:
            try:
                d = datetime.fromisoformat(due)
                when = "Today" if d.date() == datetime.now().date() else d.strftime("%b %-d")
                if d.date() < datetime.now().date():
                    when = "Overdue"
            except ValueError:
                pass
        items.append({"title": parts[0].strip(), "due": due, "when": when})
    items.sort(key=lambda r: (r["due"] == "", r["due"]))
    return items[:limit]


def battery() -> str:
    out = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True).stdout
    m = re.search(r"(\d+)%;\s*([a-z ]+)", out)
    return f"{m.group(1)}% {m.group(2).strip()}" if m else ""


def collect() -> dict:
    live = {"updated": datetime.now().strftime("%-I:%M %p"), "errors": {}}
    for key, fn in (("calendar", calendar), ("mail", mail), ("reminders", reminders), ("battery", battery)):
        try:
            live[key] = fn()
        except Exception as e:
            live["errors"][key] = str(e)[:200]
    return live


# ---------------------------------------------------------------- iMessage (needs Full Disk Access for Terminal)
import glob
import sqlite3
from pathlib import Path

CHAT_DB = Path.home() / "Library/Messages/chat.db"
_names: dict = {}


def _contact_names() -> dict:
    """phone (last 10 digits) / email -> name."""
    if _names:
        return _names
    try:
        from mac_actions import all_contacts
        for c in all_contacts():
            for ph in c["phones"]:
                _names[re.sub(r"\D", "", ph)[-10:]] = c["name"]
            for em in c["emails"]:
                _names[em.lower()] = c["name"]
    except Exception:
        pass
    return _names


def _who(handle: str) -> str:
    names = _contact_names()
    return names.get(handle.lower()) or names.get(re.sub(r"\D", "", handle)[-10:]) or handle


def _text(text, blob) -> str:
    if text:
        return text
    if blob:  # newer macOS stores the text inside an archived blob
        try:
            s = blob.split(b"NSString")[1][5:]
            n, start = (int.from_bytes(s[1:3], "little"), 3) if s[0] == 0x81 else (s[0], 1)
            return s[start:start + n].decode("utf-8", "ignore")
        except Exception:
            pass
    return "(attachment)"


def _query(sql: str, args=()) -> list:
    try:
        con = sqlite3.connect(f"file:{CHAT_DB}?mode=ro", uri=True)
    except sqlite3.OperationalError as e:
        raise RuntimeError(f"Can't open Messages ({e}). Terminal needs Full Disk Access.")
    try:
        return con.execute(sql, args).fetchall()
    except sqlite3.DatabaseError as e:
        raise RuntimeError(f"Can't read Messages ({e}). Terminal needs Full Disk Access.")
    finally:
        con.close()


APPLE_EPOCH = 978307200


def imessages(limit: int = 6, days: int = 7) -> dict:
    since = int((time.time() - APPLE_EPOCH - days * 86400) * 1e9)
    rows = _query(
        "SELECT h.id, m.text, m.attributedBody, m.date FROM message m JOIN handle h ON m.handle_id = h.ROWID "
        "WHERE m.is_read = 0 AND m.is_from_me = 0 AND m.item_type = 0 AND m.date > ? ORDER BY m.date DESC", (since,))
    latest = []
    for handle, text, blob, date in rows[:limit]:
        when = datetime.fromtimestamp(date / 1e9 + APPLE_EPOCH)
        latest.append({"from": _who(handle), "text": _text(text, blob)[:160], "when": when.strftime("%-I:%M %p")})
    return {"unread": len(rows), "latest": latest}


def recent_messages(person: str = "", limit: int = 10) -> str:
    """Recent iMessages/texts, optionally only with one person (name, number or email)."""
    rows = _query(
        "SELECT h.id, m.text, m.attributedBody, m.date, m.is_from_me FROM message m "
        "JOIN handle h ON m.handle_id = h.ROWID WHERE m.item_type = 0 ORDER BY m.date DESC LIMIT 400")
    out = []
    for handle, text, blob, date, mine in rows:
        who = _who(handle)
        if person and person.lower() not in who.lower() and re.sub(r"\D", "", person)[-10:] not in handle:
            continue
        when = datetime.fromtimestamp(date / 1e9 + APPLE_EPOCH).strftime("%a %-I:%M %p")
        out.append(f"{when} {'Me' if mine else who}: {_text(text, blob)[:200]}")
        if len(out) >= limit:
            break
    return "\n".join(reversed(out)) or f"No recent messages{' with ' + person if person else ''}."


# ---------------------------------------------------------------- Mac Notification Center (needs Full Disk Access)
import plistlib

NC_DB = Path.home() / "Library/Group Containers/group.com.apple.usernoted/db2/db"
APP_NAMES = {"com.apple.mobilesms": "Messages", "com.apple.mail": "Mail", "com.apple.ical": "Calendar",
             "com.apple.reminders": "Reminders", "com.apple.facetime": "FaceTime", "net.whatsapp.whatsapp": "WhatsApp",
             "com.hnc.discord": "Discord", "com.google.chrome": "Chrome", "com.apple.safari": "Safari",
             "com.tinyspeck.slackmacgap": "Slack", "com.spotify.client": "Spotify", "com.apple.findmy": "Find My",
             "com.apple.screentimeagent": "Screen Time", "com.apple.appstore": "App Store"}


def _app_name(ident: str) -> str:
    ident = (ident or "").lower()
    if ident in APP_NAMES:
        return APP_NAMES[ident]
    if "whatsapp" in ident:
        return "WhatsApp"
    return (ident.split(".")[-1] or "App").replace("-", " ").title()


def notifications(limit: int = 5) -> list[dict]:
    try:
        con = sqlite3.connect(f"file:{NC_DB}?mode=ro", uri=True)
        rows = con.execute("SELECT a.identifier, r.data, r.delivered_date FROM record r JOIN app a ON a.app_id = r.app_id "
                           "ORDER BY r.delivered_date DESC LIMIT ?", (limit * 3,)).fetchall()
        con.close()
    except sqlite3.Error as e:
        raise RuntimeError(f"Can't read notifications ({e}). Terminal needs Full Disk Access.")
    out = []
    for ident, data, date in rows:
        try:
            req = plistlib.loads(data).get("req", {})
        except Exception:
            continue
        title = " · ".join(x for x in (req.get("titl"), req.get("subt")) if x)
        body = req.get("body") or ""
        if not (title or body):
            continue
        when = datetime.fromtimestamp((date or 0) + APPLE_EPOCH)
        out.append({"app": _app_name(ident), "title": title[:80], "body": body[:140],
                    "when": when.strftime("%-I:%M %p") if when.date() == datetime.now().date() else when.strftime("%b %-d")})
        if len(out) >= limit:
            break
    return out
