"""
Which language JARVIS listens and answers in.

"auto" = answer in whatever language you just used. Anything else ("Bengali", "Hindi", "Klingon"...) is fixed:
JARVIS expects you to speak it (much better transcription) and always answers in it.
The choice is saved in settings.json.
"""

import json
import re
import subprocess
from pathlib import Path

SETTINGS_FILE = Path(__file__).resolve().parent / "settings.json"

# name -> macOS voice locale (used only for the free backup voice)
LANGUAGES = {
    "English": "en", "Arabic": "ar", "Bengali": "bn", "Chinese (Mandarin)": "zh", "Dutch": "nl", "French": "fr",
    "German": "de", "Greek": "el", "Gujarati": "gu", "Hebrew": "he", "Hindi": "hi", "Indonesian": "id",
    "Italian": "it", "Japanese": "ja", "Kannada": "kn", "Korean": "ko", "Malayalam": "ml", "Marathi": "mr",
    "Polish": "pl", "Portuguese": "pt", "Punjabi": "pa", "Russian": "ru", "Spanish": "es", "Swahili": "sw",
    "Tamil": "ta", "Telugu": "te", "Thai": "th", "Turkish": "tr", "Ukrainian": "uk", "Urdu": "ur", "Vietnamese": "vi",
}

# writing system -> locale, to pick a backup voice that can actually read the text
_SCRIPTS = [("ঀ-৿", "bn"), ("ऀ-ॿ", "hi"), ("਀-੿", "pa"), ("઀-૿", "gu"),
            ("஀-௿", "ta"), ("ఀ-౿", "te"), ("ಀ-೿", "kn"), ("ഀ-ൿ", "ml"),
            ("฀-๿", "th"), ("֐-׿", "he"), ("؀-ۿ", "ar"), ("Ͱ-Ͽ", "el"),
            ("가-힯", "ko"), ("぀-ヿ", "ja"), ("一-鿿", "zh"), ("Ѐ-ӿ", "ru")]


def _load() -> dict:
    try:
        return json.loads(SETTINGS_FILE.read_text())
    except Exception:
        return {}


_settings = _load()


def _save() -> None:
    SETTINGS_FILE.write_text(json.dumps(_settings, indent=2, ensure_ascii=False) + "\n")


def current() -> str:
    return _settings.get("language", "auto")


def is_auto() -> bool:
    return current() == "auto"


def set_language(name: str) -> str:
    """Accepts a listed language, "auto", or any other language name. Returns the saved name."""
    name = " ".join(str(name).split())[:40]
    if not name or not re.fullmatch(r"[^\W\d_][\w\s()'\-]*", name):
        raise ValueError("That doesn't look like a language name.")
    if name.lower() in ("auto", "automatic", "any", "match me", "same as me"):
        name = "auto"
    else:
        match = next((k for k in LANGUAGES if k.lower().split(" (")[0] == name.lower().split(" (")[0]), None)
        name = match or name.title()
    _settings["language"] = name
    _save()
    return name


def reply_rule() -> str:
    if is_auto():
        return ("Always reply in the same language as the user's latest message, in that language's normal script. "
                "This applies even when tool results are in English.")
    return (f"The user chose {current()}. ALWAYS reply in {current()}, in its normal script, whatever language the "
            "user or the tool results use. Messages you write for other people are in the language the user asks for, "
            "or the language of their request if they don't say.")


def hearing_hint(spoken: str = "") -> str:
    """Tells the transcriber what to expect. Guessing between all languages garbles many of them."""
    if not is_auto():
        lang = current()
        if lang == "English":
            return " The speaker is most likely speaking English."
        return (f" The speaker is speaking {lang}. Write {lang} words in the normal {lang} script. "
                "Only if the whole sentence is clearly English, write it in English.")
    if spoken:
        return f" The speaker uses one of these languages: {spoken}."
    return ""


def phrase(text: str, translate) -> str:
    """One of JARVIS's fixed lines, in the chosen language. Translated once, then remembered."""
    if is_auto() or current() == "English":
        return text
    saved = _settings.setdefault("phrases", {}).setdefault(current(), {})
    if text not in saved:
        try:
            out = translate(text, current())
        except Exception:
            return text
        if not out:
            return text
        saved[text] = out
        _save()
    return saved[text]


def text_locale(text: str) -> str:
    """Best guess at the locale needed to read `text` aloud."""
    chosen = LANGUAGES.get(current(), "")
    for chars, locale in _SCRIPTS:
        if re.search(f"[{chars}]", text):
            same_script = {"hi": {"mr"}, "ar": {"ur"}, "ru": {"uk"}, "zh": {"ja"}}.get(locale, set())
            return chosen if chosen in same_script else locale
    return chosen or "en"


_voices: list = []


def mac_voice(text: str, english_voice: str) -> str | None:
    """A macOS voice that can read `text`, or None if this Mac has none for that language."""
    locale = text_locale(text)
    if locale == "en":
        return english_voice
    if not _voices:
        out = subprocess.run(["say", "-v", "?"], capture_output=True, text=True).stdout
        for line in out.splitlines():
            m = re.match(r"(.+?)\s+([a-z]{2,3})_\w+\s+#", line)
            if m:
                _voices.append((m.group(1).strip(), m.group(2)))
    return next((name for name, loc in _voices if loc == locale), None)
