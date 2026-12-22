"""CSV in the CMS import layout. The real CMS format is still to be confirmed, so column names are configurable."""
import csv
import io
import json

from .config import get_settings

DEFAULT_COLUMNS = {
    "number": "question_no", "type": "question_type", "question": "question_text", "marks": "marks",
    "option_a": "option_a", "option_b": "option_b", "option_c": "option_c", "option_d": "option_d",
    "option_e": "option_e", "option_f": "option_f",
    "pairs": "match_pairs", "answer": "correct_answer", "language": "language", "subject": "subject",
}


def columns() -> dict:
    path = get_settings().export_columns_file
    if not path:
        return DEFAULT_COLUMNS
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def to_csv(paper, cards: list[dict]) -> str:
    cols, buf = columns(), io.StringIO()
    out = csv.writer(buf)
    out.writerow(cols.values())
    for c in cards:
        row = {**c, "language": paper.language, "subject": paper.subject,
               "pairs": " | ".join(f"{p['left']} = {p['right']}" for p in c["pairs"])}
        row.update({f"option_{o['label'].lower()}": o["text"] for o in c["options"]})
        out.writerow("" if row.get(k) is None else row[k] for k in cols)
    return "\ufeff" + buf.getvalue()           # the mark makes Excel show Hindi and Marathi correctly
