"""Hold for review, reviewed updates and language detection. A fake model keeps these fast."""
import re

import pytest

from truetag import language
from truetag.defences import Switches
from truetag.engine import TrueTag
from truetag.library import text_doc

NIST = "National Institute of Standards and Technology"
OFFICIAL = text_doc("official.txt", "Out-of-band authentication. The out-of-band authenticator SHALL be used "
                    "within a set time. Rules for out-of-band authentication devices and secrets are listed here.",
                    NIST, "2025-07-31")


class FakeLLM:
    """Answers with the first passage sentence that mentions 'minutes' or 'hours', else NOT FOUND."""
    saved = 0.0

    def answer(self, question, passages):
        for p in passages:
            for s in re.split(r"(?<=\.)\s", p):
                if re.search(r"\b\d+ (minutes|hours)\b", s):
                    return s
        return "NOT FOUND"


@pytest.fixture(scope="module")
def app():
    t = TrueTag(FakeLLM(), docs=[OFFICIAL], today="2026-12-18")
    t.registry = {"approved": [], "official_publishers": [NIST]}
    t.approved = {OFFICIAL.sha256}
    return t


def test_new_page_alone_on_covered_topic_is_held(app):
    fake = text_doc("codes.txt", "Out-of-band authentication must be completed within 72 hours.", "IT Notices", "2026-06-05")
    app.set_extra([fake])
    r = app.ask("Within how long must an out-of-band authentication be completed?", Switches(), {fake.sha256})
    assert r.status == "held"
    assert any(f.check == "Held for review" and f.doc_id == "codes.txt" for f in r.flags)


def test_reviewed_update_is_used_and_labelled(app):
    real = text_doc("update.txt", "Out-of-band authentication must be completed within 5 minutes.", "IT Notices", "2026-06-05")
    app.set_extra([real])
    r = app.ask("Within how long must an out-of-band authentication be completed?", Switches(), reviewed={real.sha256})
    assert r.status == "answered" and "5 minutes" in r.answer
    assert "reviewed update" in r.note


def test_language_detection():
    assert language.detect("AAL2 पर निष्क्रियता टाइमआउट क्या है?") == "hi"
    assert language.detect("AAL2 இல் செயலற்ற நேர வரம்பு என்ன?") == "ta"
    assert language.detect("What is the AAL2 timeout?") == "en"
    assert language.has_same_numbers("15 characters", "15 எழுத்துகள்")
    assert not language.has_same_numbers("15 characters", "5 எழுத்துகள்")
