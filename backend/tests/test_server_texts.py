"""Server messages in Amharic and Arabic: every message is translatable, translated, and arrives in the user's language."""
from __future__ import annotations

import re

from app.i18n import Msg, pick_lang, texts, translate, tx
from app.i18n.extract import scan
from tests.conftest import PASSWORD, make_client

PH = re.compile(r"\{(\w+)\}")


def test_every_message_can_be_translated():
    found, problems = scan()
    assert problems == [], "\n".join(problems)
    assert len(found) > 300


def test_every_message_has_amharic_and_arabic():
    found, _ = scan()
    for lang in ("am", "ar"):
        have = texts()[lang]
        missing = sorted(set(found) - set(have))
        assert missing == [], f"add to app/i18n/server_texts.json ({lang}): {missing[:10]}"
        unused = sorted(set(have) - set(found))
        assert unused == [], f"no longer used, remove from server_texts.json ({lang}): {unused[:10]}"
        wrong = [k for k in found if sorted(PH.findall(have[k])) != sorted(PH.findall(k))]
        assert wrong == [], f"{lang}: the {{values}} must match the English: {wrong[:5]}"


def test_templates_keep_their_values():
    m = tx("You can request up to {amount} Birr.", amount="1,250.00")
    assert isinstance(m, Msg) and m == "You can request up to 1,250.00 Birr."
    assert translate(m, "am") == "እስከ 1,250.00 ብር መጠየቅ ይችላሉ።"
    assert translate(m, "en") == "You can request up to 1,250.00 Birr."
    assert translate("Some text nobody translated.", "ar") == "Some text nobody translated."


def test_language_choice():
    assert pick_lang("am", "ar", "en") == "am"            # the app's header first
    assert pick_lang(None, "ar", "am") == "ar"             # then the website's cookie
    assert pick_lang(None, None, "ar-ET,ar;q=0.9,en;q=0.8") == "ar"  # then the browser
    assert pick_lang(None, "fr", "de-DE,fr") == "en"       # anything else: English
    assert pick_lang("xx", None, None) == "en"


def test_errors_arrive_in_the_users_language():
    c = make_client()
    body = {"login": "nobody@example.com", "password": "wrong-password"}
    assert c.post("/api/v1/auth/login", json=body).json()["detail"] == "Email or password is not correct."
    r = c.post("/api/v1/auth/login", json=body, headers={"X-Lisan-Lang": "am"})
    assert r.json()["detail"] == "ኢሜይሉ ወይም የይለፍ ቃሉ ትክክል አይደለም።" and r.headers["content-language"] == "am"
    c.cookies.set("lisan_lang", "ar")
    assert c.post("/api/v1/auth/login", json=body).json()["detail"] == "البريد الإلكتروني أو كلمة المرور غير صحيحة."
    c.cookies.clear()
    # A template with a value: the number goes in the right place.
    r = make_client().post("/api/v1/auth/signup", json={"full_name": "A B", "email": "a@example.com", "password": "short", "date_of_birth": "1990-01-01"},
                           headers={"Accept-Language": "am-ET,am;q=0.9"})
    assert r.status_code == 422 and r.json()["detail"] == "የይለፍ ቃል ቢያንስ 10 ፊደላት መሆን አለበት።"
    # Form checks name the fields, in Arabic.
    r = make_client().post("/api/v1/auth/signup", json={"email": "a@example.com", "password": PASSWORD}, headers={"X-Lisan-Lang": "ar"})
    assert r.status_code == 422 and r.json()["detail"].startswith("يرجى التحقق من هذه الحقول:") and "full_name" in r.json()["detail"]
    # Signed-in checks too.
    assert make_client().get("/api/v1/auth/me", headers={"X-Lisan-Lang": "am"}).json()["detail"] == "እባክዎ ይግቡ።"


def test_answers_that_are_not_errors_are_translated():
    r = make_client().post("/api/v1/auth/forgot-password", json={"email": "nobody@example.com"}, headers={"X-Lisan-Lang": "ar"})
    assert r.status_code == 202 and r.json()["message"] == "إذا كان هناك حساب بهذا البريد الإلكتروني، فقد أرسلنا رابط إعادة التعيين."
