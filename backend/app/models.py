"""Pydantic schemas: the shape of data coming in and out.

Everything the AI sends back is clipped and cleaned here, so a rude or broken
answer can never crash the app or flood the screen.
"""
from typing import Literal

from pydantic import BaseModel, Field, field_validator


def _clip(value, limit):
    return value.strip()[:limit] if isinstance(value, str) else value


def _ids(value):
    if not isinstance(value, list):
        return []
    return [str(v).strip()[:30] for v in value if str(v).strip()][:10]


class Requirement(BaseModel):
    text: str
    quote: str = ""
    covers: list[str] = Field(default_factory=list)
    partial: list[str] = Field(default_factory=list)  # touched on, but not fully answered
    done_when: str = ""
    polarity: Literal["include", "exclude"] = "include"  # "exclude" = the client said NO to it

    @field_validator("text", "done_when", mode="before")
    @classmethod
    def clip_short(cls, value):
        return _clip(value, 300) if value is not None else ""

    @field_validator("quote", mode="before")
    @classmethod
    def clip_quote(cls, value):
        return _clip(value, 500) if value is not None else ""

    @field_validator("covers", "partial", mode="before")
    @classmethod
    def clean_ids(cls, value):
        return _ids(value)

    @field_validator("polarity", mode="before")
    @classmethod
    def clean_polarity(cls, value):
        return "exclude" if str(value).strip().lower() == "exclude" else "include"


class Assumption(BaseModel):
    text: str

    @field_validator("text", mode="before")
    @classmethod
    def clip_text(cls, value):
        return _clip(value, 300)


class Extraction(BaseModel):
    requirements: list[Requirement] = Field(default_factory=list)
    assumptions: list[Assumption] = Field(default_factory=list)

    @field_validator("requirements", mode="before")
    @classmethod
    def few_requirements(cls, value):
        return value[:40] if isinstance(value, list) else []

    @field_validator("assumptions", mode="before")
    @classmethod
    def few_assumptions(cls, value):
        return value[:8] if isinstance(value, list) else []


Source = Literal["typed", "voice", "screenshot"]


class AnalyzeRequest(BaseModel):
    project_type: Literal["website", "webapp"] = "website"
    messages: list[str] = Field(min_length=1, max_length=20)
    sources: list[Source] | None = None

    @field_validator("messages")
    @classmethod
    def clean(cls, value):
        value = [m.strip() for m in value if m.strip()]
        if not value:
            raise ValueError("Please paste the client's message first.")
        if sum(len(m) for m in value) > 8000:
            raise ValueError("That is too long. Please keep it under 8000 characters.")
        return value


class ReplyRequest(BaseModel):
    message: str
    source: Source = "typed"

    @field_validator("message")
    @classmethod
    def clean(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("Please paste the client's reply first.")
        if len(value) > 4000:
            raise ValueError("That reply is too long. Please keep it under 4000 characters.")
        return value


class AnswersRequest(BaseModel):
    answers: dict[str, str] = Field(max_length=30)

    @field_validator("answers")
    @classmethod
    def clean(cls, value):
        return {k[:40]: v.strip()[:500] for k, v in value.items() if v.strip()}


class DecisionsRequest(BaseModel):
    decisions: dict[str, Literal["approved", "rejected", "undecided"]] = Field(max_length=40)
    comments: dict[str, str] = Field(default_factory=dict, max_length=40)

    @field_validator("comments")
    @classmethod
    def clean(cls, value):
        return {k[:40]: v.strip()[:300] for k, v in value.items() if v.strip()}


class SignoffRequest(BaseModel):
    name: str
    agree: bool

    @field_validator("name")
    @classmethod
    def clean(cls, value):
        value = " ".join(value.split())
        if len(value) < 2 or len(value) > 80:
            raise ValueError("Please type your full name (2 to 80 letters).")
        return value


class ProofRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    claim: str = Field(default="", max_length=300)
    quote: str = Field(default="", max_length=500)
    polarity: Literal["include", "exclude"] = "include"


class PreviewRequest(BaseModel):
    project_type: Literal["website", "webapp"] = "website"
    message: str = Field(default="", max_length=6000)


class EstimateRequest(BaseModel):
    rate: float | None = Field(default=None, ge=50, le=50000)
    buffer: float | None = Field(default=None, ge=0, le=100)
    hours_per_day: float | None = Field(default=None, ge=1, le=12)
    published: bool | None = None


class PackageRequest(BaseModel):
    package_id: Literal["essentials", "recommended", "stretch"]
