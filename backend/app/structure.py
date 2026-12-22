"""Transcript -> question card: rules first, one LLM call, then a check that every word was really spoken."""
import json
import re
from collections import Counter

from .rules import FALSE_WORDS, NUM, TRUE_WORDS, clean_stem, normalise, parse_rules
from .schema import QTYPES, Card

SYSTEM = """You turn a teacher's dictated test question into JSON. Copy the teacher's own words and language. Never translate, answer, correct or add anything.
If something was not said, use null or []. Leave question number, marks, options and the answer out of "question".
JSON keys:
 "type": one of mcq, true_false, fill_blank, match, short_answer, long_answer, or null if unclear
 "question": the question text only; write a spoken "dash" or "blank" as _____
 "options": [{"label":"A","text":"..."}] for mcq, else []
 "pairs": [{"left":"...","right":"..."}] for match, else []
 "answer": option letter for mcq, "True"/"False" for true_false, otherwise the dictated answer text; null if not dictated
Reply with the JSON object only."""
SHOTS = [
 ("Question 1, one mark, which gas do plants absorb? Options are oxygen, carbon dioxide and nitrogen.",
  {"type":"mcq","question":"Which gas do plants absorb?","options":[{"label":"A","text":"oxygen"},{"label":"B","text":"carbon dioxide"},{"label":"C","text":"nitrogen"}],"pairs":[],"answer":None}),
 ("प्रश्न दो, तीन अंक, जोड़ी मिलाइए, गाय का घास, शेर का मांस",
  {"type":"match","question":"जोड़ी मिलाइए","options":[],"pairs":[{"left":"गाय","right":"घास"},{"left":"शेर","right":"मांस"}],"answer":None}),
]

def read_json(reply):
    reply = reply.split("</think>")[-1]
    try:
        d = json.loads(reply[reply.index("{"):reply.rindex("}") + 1])
        return d if isinstance(d, dict) else {}
    except ValueError:
        return {}

def canon(text): return [str(NUM.get(w, w)) for w in normalise(text).split()]
def grounded(value, transcript):
    """True if every word of value was spoken, counting repeats."""
    return bool(canon(value)) and not Counter(canon(value)) - Counter(canon(transcript))

def structure(text, lang, words=(), llm=None, low_word_prob=0.5):
    """Transcript -> (Card, {field: reason to check it})"""
    r, flags = parse_rules(text, lang), {}
    d = llm(text) if llm else {}
    if llm and not d: flags["question"] = "The AI draft failed, so only simple rules were used"
    s = lambda v: v.strip() if isinstance(v, str) else ""
    items = lambda key: [x for x in d.get(key) or [] if isinstance(x, dict)]

    kind = r["type"]
    if kind is None and d.get("type") in QTYPES:
        kind = d["type"]; flags["type"] = "Type was not spoken, this is a guess"
    if r["options"]: kind = "mcq"

    question, q = r["stem"], s(d.get("question"))
    if q:
        spoken = q.replace("_", " ")
        lost = kind in ("short_answer", "long_answer", "true_false", "fill_blank") and len(canon(spoken)) < 0.6 * len(canon(r["stem"].replace("_", " ")))
        if not grounded(spoken, text): flags["question"] = "AI wording differed from your speech, so your own words are shown"
        elif lost: flags["question"] = "AI shortened the question, so your own words are shown"
        else: question = clean_stem(q, kind)

    options = r["options"]
    if kind == "mcq" and not options:
        said = [o for o in items("options") if grounded(s(o.get("text")), text)]
        if len(said) < len(items("options")): flags["options"] = "An option you did not say was removed"
        options = [{"label": "ABCDEFGHIJ"[i], "text": s(o["text"])} for i, o in enumerate(said[:10])]
    pairs = []
    if kind == "match":
        said = [p for p in items("pairs") if grounded(s(p.get("left")), text) and grounded(s(p.get("right")), text)]
        if len(said) < len(items("pairs")): flags["pairs"] = "A pair you did not say was removed"
        pairs = [{"left": s(p["left"]), "right": s(p["right"])} for p in said]

    # The answer comes from the rules, or from the LLM only if the teacher used an answer word.
    answer = r["answer"]
    if answer is None and s(d.get("answer")) and re.search(r" (?:answer|ans|उत्तर|जवाब|आंसर) ", " " + normalise(text) + " "):
        a = s(d["answer"])
        if (kind == "mcq" and a in [o["label"] for o in options]) or a in ("True", "False") or grounded(a, text):
            answer = a; flags["answer"] = "Please confirm this is the answer"
    if kind == "mcq" and answer and answer not in [o["label"] for o in options]:
        same = [o["label"] for o in options if normalise(o["text"]) == normalise(answer)]
        answer = same[0] if same else answer
    if kind == "true_false" and answer not in (None, "True", "False"):
        w = normalise(answer); answer = "True" if w in TRUE_WORDS else "False" if w in FALSE_WORDS else answer

    for f in ("number", "marks"):
        if r[f] is None: flags[f] = "Not heard"
    card = Card(number=r["number"] or None, marks=r["marks"] if r["marks"] and r["marks"] <= 100 else None, type=kind, question=question, options=options, pairs=pairs, answer=answer)
    if answer is None: flags["answer"] = "No answer was dictated"

    low = {normalise(w) for w, p in words if p < low_word_prob} - {""}
    for f, val in {"question": card.question, "options": " ".join(o.text for o in card.options), "answer": card.answer or "",
                   "pairs": " ".join(p.left + " " + p.right for p in card.pairs)}.items():
        hit = [w for w in dict.fromkeys(normalise(val).split()) if w in low]
        if hit: flags[f] = (flags[f] + "; " if f in flags else "") + "Unclear audio: " + ", ".join(hit[:6])
    return card, flags
