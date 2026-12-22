import pytest
from app.rules import normalise, parse_rules
from app.schema import Card
from app.structure import structure
from sentences import TESTS

NEEDS_LLM = {"match"}                          # pairs are left to the LLM


@pytest.mark.parametrize("t", TESTS, ids=lambda t: f"{t['lang']}-{t['gold']['type']}-{t['gold']['number']}")
def test_rules_alone(t):
    g = t["gold"]
    card, _ = structure(t["text"], t["lang"])
    assert (card.number, card.marks) == (g["number"], g["marks"])
    if g["type"] in NEEDS_LLM or (g["type"] == "mcq" and not card.options):
        return
    n = lambda s: normalise((s or "").replace("_", " "))
    assert card.type == g["type"]
    assert n(card.question) == n(g["question"])
    assert n(card.answer) == n(g["answer"])
    assert [o.text for o in card.options] == g["options"]


def test_words_never_spoken_are_not_used():
    card, flags = structure("What is osmosis", "en", llm=lambda _: {"type": "short_answer", "question": "What is osmosis in plants", "answer": "water"})
    assert card.question == "What is osmosis" and card.answer is None and "question" in flags
    card, flags = structure("match the following cow with calf dog with puppy", "en", llm=lambda _: {
        "type": "match", "question": "Match the following", "pairs": [{"left": "cow", "right": "calf"}, {"left": "dog", "right": "puppy"}, {"left": "hen", "right": "chick"}]})
    assert len(card.pairs) == 2 and "pairs" in flags


@pytest.mark.parametrize("junk", [{}, {"type": 5, "options": ["x"], "pairs": None, "answer": ["q"], "question": {}}])
def test_bad_llm_output_never_breaks_a_draft(junk):
    card, _ = structure("Question 2, one mark, define force", "en", llm=lambda _: junk)
    assert card.question == "Define force"


def test_unclear_words_are_flagged():
    _, flags = structure("Question 2, one mark, define force", "en", words=[("force", 0.2)])
    assert "force" in flags["question"]


def test_ka_means_a_in_hindi_and_c_in_marathi():
    assert parse_rules("विकल्प क एक विकल्प ख दो", "hi")["options"][0]["label"] == "A"
    assert parse_rules("पर्याय अ एक पर्याय ब दोन पर्याय क तीन", "mr")["options"][2]["label"] == "C"


def test_card_checks():
    assert Card(type="mcq", marks=1, question="q", options=[{"label": "A", "text": "x"}, {"label": "B", "text": "y"}], answer="C").errors()
    assert not Card(type="short_answer", marks=1, question="q").errors()
