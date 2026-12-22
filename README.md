# Voice dictation for test papers

A teacher says one question in English, Hindi or Marathi. The app writes it down, drafts a question card, highlights anything doubtful, and adds it to the paper only when the teacher approves. The finished paper exports as CSV or prints.

**Status:** proof of concept. Tested end to end with stand-in speech and LLM servers. **Accuracy with real models and real teachers has not been measured yet**; use the benchmark notebook for that.

## Run it

You need Docker.

```bash
git clone https://github.com/Atharvichewale/voice_dictation_poc && cd voice_dictation_poc
cp .env.example .env        # set POSTGRES_PASSWORD and ADMIN_PASSWORD
docker compose up -d --build
```

Open http://localhost:8000 and log in with the administrator account. Add teachers under **Teachers and report**.

The first dictation downloads the speech model, so it takes longer than the rest.

**On a server, for phones:** browsers allow the microphone only over https. Point a domain at the server, set `DOMAIN` in `.env`, then run `docker compose --profile https up -d`.

## Choose the speech and LLM services

Set these in `.env`. Speech can differ per language, for example `ASR_PROVIDER_MR=sarvam`.

| Speech | Cost | Where audio goes | Word-level highlighting |
|---|---|---|---|
| `local` (Whisper) | free | stays on your server | yes |
| `sarvam` | paid per use | Sarvam AI | no |
| `openai` (any compatible server) | depends | that server | no |

Without an LLM (`LLM_BASE_URL` empty), rules alone still read the number, marks, options, answer and spoken question types. You need the LLM for match-the-pairs and for options said without "option A, option B".

`WHISPER_MODEL=small` runs on a CPU but is a starting point, not a recommendation for Hindi or Marathi. Pick the model from benchmark results.

## How a question is handled

1. Silence is removed and the clip is transcribed. Audio is held in memory for the request (large uploads may briefly use a temporary file) and is never stored.
2. Rules read the number, marks, options, answer and spoken type.
3. One LLM call fills the rest. Any wording the teacher did not say is dropped and flagged.
4. The teacher fixes, re-dictates single fields, and approves. Nothing is saved before that.
5. Approvals and corrections are logged for the pilot report: questions saved with no edits, time per question, repeat use.

## CMS export

The real import format is **still to be confirmed**. Column names are placeholders in `backend/app/export.py`. To change them without editing code, set `EXPORT_COLUMNS_FILE` to a JSON file of `{"field": "column name"}`, in the order you want.

## Develop

```bash
cd backend && python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
pytest
ADMIN_PASSWORD=change-me-1 COOKIE_SECURE=false uvicorn app.main:app --reload    # uses SQLite
```

```bash
cd frontend && npm ci && npm run dev      # http://localhost:5173, forwards /api to port 8000
```

| Folder | Contents |
|---|---|
| `backend/app/rules.py`, `structure.py` | reading a question out of a transcript |
| `backend/app/speech.py`, `llm.py` | speech and LLM services |
| `backend/app/main.py` | API |
| `frontend/src` | web app |
| `notebooks` | Kaggle notebook: speech benchmark (Gate 2) and an earlier demo |

## Before real use

- Get consent before recording anyone, and keep pupils' names out of dictations.
- Back up the `db` volume. The first schema change will need a migration tool; tables are only created, not altered.
- Run one app process. The login limiter is in memory.
- Not included: maths and chemical notation, live CMS connection, languages beyond these three.
