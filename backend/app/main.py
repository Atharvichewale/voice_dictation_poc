"""HTTP API. The built web app is served from the same address."""
from contextlib import asynccontextmanager
from pathlib import Path
from statistics import median
from typing import Literal, Optional
from urllib.parse import quote

from fastapi import APIRouter, Cookie, Depends, FastAPI, File, Form, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import text as sql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import auth, speech
from .config import get_settings
from .db import AudioUsage, Base, EditLog, LoginSession, Paper, Question, SessionLocal, Teacher, engine, get_db
from .export import to_csv
from .llm import get_llm
from .rules import FALSE_WORDS, OPT, TRUE_WORDS, letter_map, normalise, parse_rules, to_int
from .schema import QTYPES, Card
from .structure import structure

Lang = Literal["en", "hi", "mr"]


@asynccontextmanager
async def lifespan(_):
    Base.metadata.create_all(engine)
    s = get_settings()
    with SessionLocal() as db:
        if s.admin_password and not db.query(Teacher).first():
            db.add(Teacher(username=s.admin_username.strip().lower(), password_hash=auth.hash_password(s.admin_password), is_admin=True))
            db.commit()
    yield


app = FastAPI(title="Voice dictation for test papers", lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)
api = APIRouter(prefix="/api")


# ---------- accounts ----------
class Login(BaseModel):
    username: str = Field(max_length=60)
    password: str = Field(max_length=200)


class NewTeacher(BaseModel):
    username: str = Field(min_length=2, max_length=60, pattern=r"^[A-Za-z0-9._-]+$")
    password: str = Field(min_length=8, max_length=200)


class NewPassword(BaseModel):
    password: str = Field(min_length=8, max_length=200)


def me_json(t: Teacher):
    return {"id": t.id, "username": t.username, "is_admin": t.is_admin}


@api.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(sql("SELECT 1"))
    return {"ok": True}


@api.post("/login")
def login(body: Login, response: Response, db: Session = Depends(get_db)):
    teacher, token = auth.log_in(db, body.username, body.password)
    s = get_settings()
    response.set_cookie(auth.COOKIE, token, max_age=s.session_days * 86400, httponly=True, secure=s.cookie_secure, samesite="strict", path="/")
    return me_json(teacher)


@api.post("/logout", status_code=204)
def logout(response: Response, db: Session = Depends(get_db), token: Optional[str] = Cookie(None, alias=auth.COOKIE)):
    auth.log_out(db, token)
    response.delete_cookie(auth.COOKIE, path="/")


@api.get("/me")
def me(t: Teacher = Depends(auth.current_teacher)):
    return me_json(t)


@api.get("/teachers")
def teachers(_: Teacher = Depends(auth.current_admin), db: Session = Depends(get_db)):
    return [me_json(t) for t in db.query(Teacher).order_by(Teacher.created_at)]


@api.post("/teachers", status_code=201)
def add_teacher(body: NewTeacher, _: Teacher = Depends(auth.current_admin), db: Session = Depends(get_db)):
    t = Teacher(username=body.username.lower(), password_hash=auth.hash_password(body.password))
    db.add(t)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "That username is already taken.")
    return me_json(t)


@api.put("/teachers/{teacher_id}/password", status_code=204)
def set_password(teacher_id: str, body: NewPassword, _: Teacher = Depends(auth.current_admin), db: Session = Depends(get_db)):
    t = db.get(Teacher, teacher_id)
    if not t:
        raise HTTPException(404, "Teacher not found.")
    t.password_hash = auth.hash_password(body.password)
    db.query(LoginSession).filter_by(teacher_id=t.id).delete()      # sign out everywhere
    db.commit()


# ---------- papers ----------
class PaperIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    subject: str = Field(min_length=1, max_length=100)
    language: Lang
    total_marks: int = Field(ge=1, le=1000)
    mix: dict[Literal["mcq", "true_false", "fill_blank", "match", "short_answer", "long_answer"], int] = {}


def own_paper(paper_id: str, t: Teacher = Depends(auth.current_teacher), db: Session = Depends(get_db)) -> Paper:
    p = db.get(Paper, paper_id)
    if not p or p.teacher_id != t.id:
        raise HTTPException(404, "Paper not found.")
    return p


def in_order(p: Paper) -> list[Question]:
    return sorted(p.questions, key=lambda q: q.card.get("number") or 10**6)


def checks(p: Paper) -> dict:
    """Marks total, question mix and numbering, compared with what the teacher set up."""
    cards = [q.card for q in p.questions]
    marks = sum(c["marks"] for c in cards)
    numbers = [c["number"] for c in cards if c["number"]]
    warnings = []
    if cards and marks != p.total_marks:
        warnings.append(f"Marks add up to {marks}, not {p.total_marks}.")
    for n in sorted({n for n in numbers if numbers.count(n) > 1}):
        warnings.append(f"Question number {n} is used more than once.")
    if len(numbers) < len(cards):
        warnings.append(f"{len(cards) - len(numbers)} without a question number.")
    no_key = sum(1 for c in cards if c["type"] in ("mcq", "true_false", "fill_blank") and not c["answer"])
    if no_key:
        warnings.append(f"{no_key} objective question{'s' if no_key > 1 else ''} without an answer.")
    mix = [{"type": k, "want": p.mix.get(k, 0), "have": sum(c["type"] == k for c in cards)} for k in QTYPES]
    return {"marks": marks, "warnings": warnings, "mix": [m for m in mix if m["want"] or m["have"]]}


def paper_json(p: Paper, full=True):
    out = {"id": p.id, "title": p.title, "subject": p.subject, "language": p.language, "total_marks": p.total_marks, "mix": p.mix,
           "created_at": p.created_at, "count": len(p.questions), "checks": checks(p)}
    if full:
        out["questions"] = [{"id": q.id, "card": q.card, "transcript": q.transcript} for q in in_order(p)]
    return out


@api.get("/papers")
def papers(t: Teacher = Depends(auth.current_teacher), db: Session = Depends(get_db)):
    return [paper_json(p, full=False) for p in db.query(Paper).filter_by(teacher_id=t.id).order_by(Paper.created_at.desc())]


@api.post("/papers", status_code=201)
def create_paper(body: PaperIn, t: Teacher = Depends(auth.current_teacher), db: Session = Depends(get_db)):
    p = Paper(teacher_id=t.id, **body.model_dump())
    db.add(p)
    db.commit()
    return paper_json(p)


@api.get("/papers/{paper_id}")
def get_paper(p: Paper = Depends(own_paper)):
    return paper_json(p)


@api.put("/papers/{paper_id}")
def update_paper(body: PaperIn, p: Paper = Depends(own_paper), db: Session = Depends(get_db)):
    for k, v in body.model_dump().items():
        setattr(p, k, v)
    db.commit()
    return paper_json(p)


@api.delete("/papers/{paper_id}", status_code=204)
def delete_paper(p: Paper = Depends(own_paper), db: Session = Depends(get_db)):
    db.delete(p)
    db.commit()


@api.get("/papers/{paper_id}/export.csv")
def export_paper(p: Paper = Depends(own_paper)):
    if not p.questions:
        raise HTTPException(409, "Approve at least one question before exporting.")
    return Response(to_csv(p, [q.card for q in in_order(p)]), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f"attachment; filename=\"paper.csv\"; filename*=UTF-8''{quote(p.title, safe='')}.csv"})


# ---------- dictation: returns drafts, saves nothing but the seconds used ----------
def hear(audio: UploadFile, lang: str, t: Teacher, db: Session) -> speech.Heard:
    limit = get_settings().max_audio_mb * 1024 * 1024
    data = audio.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, "This recording is too large. Dictate one question at a time.")
    teacher_id = t.id
    db.commit()                                # give the connection back while the model works
    try:
        heard = speech.transcribe(data, lang)
    except speech.SpeechError as e:
        raise HTTPException(422, str(e))
    db.add(AudioUsage(teacher_id=teacher_id, raw_s=heard.raw_s, billed_s=heard.billed_s))
    db.commit()
    return heard


def draft_json(text: str, lang: str, words=()):
    card, flags = structure(text, lang, words, llm=get_llm(), low_word_prob=get_settings().low_word_prob)
    return {"transcript": text, "card": card.model_dump(), "flags": flags}


@api.post("/papers/{paper_id}/dictate")
def dictate(audio: UploadFile = File(), p: Paper = Depends(own_paper), t: Teacher = Depends(auth.current_teacher), db: Session = Depends(get_db)):
    lang = p.language
    heard = hear(audio, lang, t, db)
    return draft_json(heard.text, lang, heard.words)


class TextIn(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


@api.post("/papers/{paper_id}/draft")
def draft_from_text(body: TextIn, p: Paper = Depends(own_paper), db: Session = Depends(get_db)):
    lang = p.language
    db.commit()
    return draft_json(body.text, lang)


FieldName = Literal["number", "marks", "question", "options", "answer"]


def read_field(field: str, kind: Optional[str], text: str, lang: str):
    """One re-dictated field -> its value. Raises ValueError with a hint if it does not fit the field."""
    words = normalise(text).split()
    if field in ("number", "marks"):
        nums = [n for n in map(to_int, words) if n]
        if not nums:
            raise ValueError(f"Heard “{text}”, with no number in it.")
        return nums[0]
    if field == "options":
        options = parse_rules(text, lang)["options"]
        if not options:
            raise ValueError(f"Heard “{text}”. Say the options as: option A …, option B …")
        return options
    if field == "answer":
        rest = [w for w in words if not normalise(w) in OPT_WORDS]
        letters = letter_map(lang)
        if kind == "mcq":
            if len(rest) == 1 and rest[0] in letters:
                return letters[rest[0]]
            raise ValueError(f"Heard “{text}”. Say just the option letter.")
        if kind == "true_false":
            hit = "True" if TRUE_WORDS & set(rest) else "False" if FALSE_WORDS & set(rest) else None
            if not hit:
                raise ValueError(f"Heard “{text}”. Say true or false.")
            return hit
        return text.strip().rstrip(".।")
    return text.strip()


OPT_WORDS = set(OPT[3:-1].split("|"))


@api.post("/papers/{paper_id}/dictate-field")
def dictate_field(audio: UploadFile = File(), field: FieldName = Form(), kind: Optional[str] = Form(None), p: Paper = Depends(own_paper),
                  t: Teacher = Depends(auth.current_teacher), db: Session = Depends(get_db)):
    lang = p.language
    heard = hear(audio, lang, t, db)
    try:
        return {"field": field, "heard": heard.text, "value": read_field(field, kind, heard.text, lang)}
    except ValueError as e:
        raise HTTPException(422, str(e))


# ---------- questions: only approved ones reach the database ----------
class Approval(BaseModel):
    card: Card
    draft: Optional[Card] = None               # what the AI proposed; None for a typed question
    transcript: str = Field("", max_length=5000)
    seconds: Optional[float] = Field(None, ge=0, le=7200)


def require_valid(card: Card):
    if card.errors():
        raise HTTPException(422, {"message": "This question can't be approved yet.", "problems": card.errors()})


def changed(a: dict, b: dict) -> list[str]:
    return [k for k in b if a.get(k) != b[k]]


@api.post("/papers/{paper_id}/questions", status_code=201)
def approve(body: Approval, p: Paper = Depends(own_paper), db: Session = Depends(get_db)):
    require_valid(body.card)
    q = Question(paper_id=p.id, card=body.card.model_dump(), transcript=body.transcript)
    db.add(q)
    db.flush()
    db.add(EditLog(teacher_id=p.teacher_id, question_id=q.id, kind="approved", dictated=body.draft is not None, seconds=body.seconds,
                   changed_fields=changed(body.draft.model_dump(), q.card) if body.draft else []))
    db.commit()
    db.refresh(p)
    return paper_json(p)


def own_question(question_id: str, p: Paper = Depends(own_paper), db: Session = Depends(get_db)) -> Question:
    q = db.get(Question, question_id)
    if not q or q.paper_id != p.id:
        raise HTTPException(404, "Question not found.")
    return q


@api.put("/papers/{paper_id}/questions/{question_id}")
def edit_question(card: Card, q: Question = Depends(own_question), p: Paper = Depends(own_paper), db: Session = Depends(get_db)):
    require_valid(card)
    db.add(EditLog(teacher_id=p.teacher_id, question_id=q.id, kind="edited", changed_fields=changed(q.card, card.model_dump())))
    q.card = card.model_dump()
    db.commit()
    db.refresh(p)
    return paper_json(p)


@api.delete("/papers/{paper_id}/questions/{question_id}")
def delete_question(q: Question = Depends(own_question), p: Paper = Depends(own_paper), db: Session = Depends(get_db)):
    db.delete(q)
    db.commit()
    db.refresh(p)
    return paper_json(p)


# ---------- pilot report ----------
@api.get("/report")
def report(_: Teacher = Depends(auth.current_admin), db: Session = Depends(get_db)):
    s = get_settings()
    logs = db.query(EditLog).filter_by(kind="approved", dictated=True).all()
    usage = db.query(AudioUsage).all()
    names = {t.id: t.username for t in db.query(Teacher)}

    def summary(rows):
        seconds = [r.seconds for r in rows if r.seconds is not None]
        return {"questions": len(rows), "no_edits": sum(not r.changed_fields for r in rows), "median_seconds": median(seconds) if seconds else None,
                "weeks_used": len({tuple(r.at.isocalendar()[:2]) for r in rows})}

    fields: dict[str, int] = {}
    for r in logs:
        for f in r.changed_fields:
            fields[f] = fields.get(f, 0) + 1
    billed = sum(u.billed_s for u in usage)
    return {"overall": summary(logs), "typing_baseline_s": s.typing_baseline_s,
            "teachers": [{"username": names[i], **summary([r for r in logs if r.teacher_id == i])} for i in names if any(r.teacher_id == i for r in logs)],
            "edited_fields": dict(sorted(fields.items(), key=lambda x: -x[1])),
            "audio": {"recorded_s": sum(u.raw_s for u in usage), "billed_s": billed, "estimated_cost": round(billed / 3600 * s.asr_cost_per_hour, 2)}}


app.include_router(api)

STATIC = Path(get_settings().static_dir).resolve()


@app.get("/{path:path}", include_in_schema=False)
def web_app(path: str):
    if path.startswith("api/"):
        raise HTTPException(404, "Not found.")
    f = (STATIC / path).resolve()
    if path and f.is_file() and f.is_relative_to(STATIC):
        return FileResponse(f, headers={"Cache-Control": "public, max-age=31536000, immutable"} if path.startswith("assets/") else None)
    if (STATIC / "index.html").is_file():
        return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})
    raise HTTPException(404, "The web app has not been built.")
