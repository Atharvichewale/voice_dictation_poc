# Voice dictation for teacher test creation (POC)

A teacher dictates one question in English, Hindi or Marathi. The notebook transcribes it, drafts a structured question card, and exports only the questions the teacher approves.

**Status:** tested with tiny stand-in models only. It has not yet been run on Kaggle or with the real speech and language models, so there are no accuracy results yet.

## Run it on Kaggle

1. Create a notebook, then **File → Import Notebook** and pick `voice_dictation_poc_kaggle.ipynb`.
2. Set the accelerator to **GPU T4 x2** and turn **Internet** on (needs a phone-verified account).
3. **Run All**, then open the `gradio.live` link and log in with the printed password.

Optional: add a Hugging Face token as the Kaggle secret `HF_TOKEN` to include the two gated Indian-language speech models. Accept their terms on Hugging Face first. Never commit the token.

## Pipeline

Silero VAD → speech-to-text (benchmark picks the model per language) → rule parser → one Qwen3-4B call → check against the transcript → teacher review → CSV export

## Still needed

- 20–30 consented staff-room clips, in a **private** Kaggle dataset with a `manifest.csv` (format in section 4 of the notebook). Do not commit audio here.
- The real CMS import format. `CMS_COLUMNS` in section 8 holds placeholder names.
