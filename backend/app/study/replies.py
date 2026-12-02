"""What the question writer and the graders reply with (ADR 0005).

They live here, not in `schemas.py`, because `schemas.py` imports from `questions.py`,
which uses these models. The field descriptions are part of the schema the model sees.
"""

from pydantic import BaseModel, Field


class MultipleChoiceReply(BaseModel):
    question: str
    options: list[str] = Field(description="Four options, exactly one correct.")
    answer: int = Field(description="The 0-based number of the one correct option.")
    explanation: str = Field(
        description="One or two sentences saying why, from the passage."
    )


class ShortAnswerReply(BaseModel):
    question: str
    answer: str = Field(description="The reference answer in one or two sentences.")
    explanation: str = Field(
        description="One sentence saying where the passage supports it."
    )


class EssayReply(BaseModel):
    question: str = Field(description="An open question that needs a paragraph or two.")
    rubric: list[str] = Field(
        description="3 to 5 criteria, each one idea the passage states that a good "
        "essay covers."
    )
    explanation: str = Field(
        description="One sentence saying where the passage supports the rubric."
    )


class ShortGradeReply(BaseModel):
    score: float = Field(description="From 0 to 1.")
    confidence: float = Field(description="From 0 to 1: how sure you are of the score.")
    feedback: str = Field(description="One sentence to the Student.")


class CriterionReply(BaseModel):
    met: float = Field(description="0, 0.5 or 1.")
    comment: str


class EssayGradeReply(BaseModel):
    criteria: list[CriterionReply] = Field(
        description="One per rubric criterion, in order."
    )
    confidence: float = Field(description="From 0 to 1: how sure you are.")
    feedback: str = Field(description="One or two sentences to the Student.")
