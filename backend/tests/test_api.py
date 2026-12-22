import csv
import io
import wave

import pytest
from app import speech
from app.main import app, read_field
from fastapi.testclient import TestClient

SAID = "Question 3, two marks, what is photosynthesis? Option A making food, option B breathing. Correct answer is option A."
PAPER = dict(title="Unit test १", subject="Science", language="en", total_marks=2, mix={"mcq": 1})
AUDIO = {"audio": ("q.webm", b"x", "audio/webm")}


@pytest.fixture(scope="module")
def admin():
    with TestClient(app) as c:
        assert c.post("/api/login", json=dict(username="admin", password="admin-pass-1")).status_code == 200
        yield c


@pytest.fixture
def teacher(admin):
    name = f"t{len(admin.get('/api/teachers').json())}"
    assert admin.post("/api/teachers", json=dict(username=name, password="teacher-pass")).status_code == 201
    c = TestClient(app)
    c.post("/api/login", json=dict(username=name, password="teacher-pass"))
    return c


def say(monkeypatch, text):
    monkeypatch.setattr(speech, "transcribe", lambda data, lang: speech.Heard(text, [], 20, 12))


def test_dictate_approve_edit_export(teacher, admin, monkeypatch):
    say(monkeypatch, SAID)
    p = teacher.post("/api/papers", json=PAPER).json()
    url = f"/api/papers/{p['id']}"
    d = teacher.post(url + "/dictate", files=AUDIO).json()
    assert d["card"]["answer"] == "A" and d["card"]["marks"] == 2
    assert teacher.get(url).json()["count"] == 0                # a draft is not saved
    saved = teacher.post(url + "/questions", json=dict(card=d["card"], draft=d["card"], transcript=d["transcript"], seconds=30)).json()
    assert saved["count"] == 1 and saved["checks"] == {"marks": 2, "warnings": [], "mix": [{"type": "mcq", "want": 1, "have": 1}]}

    q = saved["questions"][0]
    edited = teacher.put(f"{url}/questions/{q['id']}", json={**q["card"], "marks": 5}).json()
    assert edited["checks"]["warnings"] == ["Marks add up to 5, not 2."]
    r = teacher.get(url + "/export.csv")
    row = next(csv.DictReader(io.StringIO(r.content.decode("utf-8-sig"))))
    assert (row["question_no"], row["option_b"], row["correct_answer"], row["marks"]) == ("3", "breathing", "A", "5")
    rep = admin.get("/api/report").json()
    assert rep["overall"]["no_edits"] == rep["overall"]["questions"] and rep["audio"]["billed_s"] >= 12
    assert teacher.delete(f"{url}/questions/{q['id']}").json()["count"] == 0
    assert teacher.delete(url).status_code == 204


def test_invalid_question_is_refused(teacher):
    p = teacher.post("/api/papers", json=PAPER).json()
    r = teacher.post(f"/api/papers/{p['id']}/questions", json=dict(card=dict(type="mcq", question="x")))
    assert r.status_code == 422 and len(r.json()["detail"]["problems"]) == 2
    assert teacher.get(f"/api/papers/{p['id']}/export.csv").status_code == 409


def test_teachers_cannot_see_each_other(teacher, admin):
    p = teacher.post("/api/papers", json=PAPER).json()
    for call in (admin.get, admin.delete):
        assert call(f"/api/papers/{p['id']}").status_code == 404
    assert teacher.get("/api/teachers").status_code == 403 and teacher.get("/api/report").status_code == 403
    assert TestClient(app).get("/api/papers").status_code == 401


def test_password_reset_signs_out(teacher, admin):
    me = teacher.get("/api/me").json()
    assert admin.put(f"/api/teachers/{me['id']}/password", json=dict(password="another-pass")).status_code == 204
    assert teacher.get("/api/me").status_code == 401


def test_repeated_wrong_passwords_are_slowed():
    c = TestClient(app)
    codes = [c.post("/api/login", json=dict(username="nobody", password="x")).status_code for _ in range(9)]
    assert codes[0] == 401 and codes[-1] == 429


def test_redictate_field():
    assert read_field("marks", None, "पाँच अंक", "hi") == 5
    assert read_field("answer", "mcq", "Option B.", "en") == "B"
    assert read_field("answer", "true_false", "चूक", "mr") == "False"
    assert [o["text"] for o in read_field("options", "mcq", "option a red option b blue", "en")] == ["red", "blue"]
    with pytest.raises(ValueError):
        read_field("marks", None, "hello", "en")


def test_unreadable_and_silent_audio(teacher):
    p = teacher.post("/api/papers", json=PAPER).json()
    assert teacher.post(f"/api/papers/{p['id']}/dictate", files=AUDIO).status_code == 422
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(16000), w.writeframes(bytes(64000))
    r = teacher.post(f"/api/papers/{p['id']}/dictate", files={"audio": ("q.wav", buf.getvalue(), "audio/wav")})
    assert "No speech" in r.json()["detail"]


def test_path_traversal_is_blocked():
    assert "root:" not in TestClient(app).get("/..%2f..%2f..%2f..%2fetc/passwd").text


@pytest.mark.parametrize("fmt,codec", [("webm", "libopus"), ("mp4", "aac"), ("ogg", "libopus")])
def test_browser_formats_decode(fmt, codec):
    """Chrome records webm, Safari mp4, Firefox ogg."""
    import av
    import numpy as np
    buf = io.BytesIO()
    with av.open(buf, "w", format=fmt) as out:
        stream = out.add_stream(codec, rate=48000, layout="mono")
        tone = (np.sin(np.arange(48000) / 20) * 0.3).astype(np.float32)
        for i in range(0, 48000 - 959, 960):
            frame = av.AudioFrame.from_ndarray(tone[None, i:i + 960], format="fltp", layout="mono")
            frame.sample_rate, frame.pts = 48000, i
            out.mux(stream.encode(frame))
        out.mux(stream.encode(None))
    assert abs(len(speech.decode(buf.getvalue())) / 16000 - 1) < 0.1
