"""Questions in Tamil or Hindi. The checks and the search work in English, so the question is
translated to English first, and the answer is translated back. Both steps use the same local model."""
from __future__ import annotations

import re

NAMES = {"ta": "Tamil", "hi": "Hindi", "en": "English"}
TO_ENGLISH = ("Translate the user's text into English. Keep technical terms, numbers and units exactly. "
              "Reply with the English translation only.")


def detect(text: str) -> str:
    """ta, hi or en, from the script the text is written in."""
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return "en"
    tamil = sum("஀" <= c <= "௿" for c in letters)
    hindi = sum("ऀ" <= c <= "ॿ" for c in letters)
    best = max(("ta", tamil), ("hi", hindi), key=lambda x: x[1])
    return best[0] if best[1] >= len(letters) * 0.3 else "en"


def to_english(llm, text: str) -> str:
    return llm.chat(TO_ENGLISH, text, 120).strip(' "')


def from_english(llm, text: str, lang: str) -> str:
    system = (f"Translate the user's text into {NAMES[lang]}. Keep numbers and units as digits. "
              f"Keep technical terms such as AAL2, NIST, PIN in English. Reply with the translation only.")
    return llm.chat(system, text, 200).strip(' "')


def has_same_numbers(a: str, b: str) -> bool:
    """The translated answer must keep every number of the English one."""
    return set(re.findall(r"\d+", a)) <= set(re.findall(r"\d+", b))
