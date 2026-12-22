"""The question card and the checks that block approval."""
from typing import Literal, Optional

from pydantic import BaseModel, Field

QTYPES = ["mcq", "true_false", "fill_blank", "match", "short_answer", "long_answer"]

class Option(BaseModel):
    label: str
    text: str
class Pair(BaseModel):
    left: str
    right: str
class Card(BaseModel):
    number: Optional[int] = Field(None, ge=1)
    marks: Optional[int] = Field(None, ge=1, le=100)
    type: Optional[Literal["mcq", "true_false", "fill_blank", "match", "short_answer", "long_answer"]] = None
    question: str = ""
    options: list[Option] = []
    pairs: list[Pair] = []
    answer: Optional[str] = None

    def errors(self):
        """Things that block approval."""
        e = []
        if not self.question.strip(): e.append("question text is empty")
        if self.type is None: e.append("question type is not set")
        if self.marks is None: e.append("marks are not set")
        if self.type == "mcq":
            labels = [o.label for o in self.options]
            if len(labels) < 2: e.append("an MCQ needs at least 2 options")
            if len(set(labels)) < len(labels): e.append("two options share a letter")
            if any(not o.text.strip() for o in self.options): e.append("an option is empty")
            if self.answer and self.answer not in labels: e.append(f"answer '{self.answer}' is not one of the option letters")
        if self.type == "true_false" and self.answer and self.answer not in ("True", "False"): e.append("answer must be True or False")
        if self.type == "match" and len(self.pairs) < 2: e.append("a match question needs at least 2 pairs")
        return e
