from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


ResearchMemoryType = Literal[
    "belief",
    "decision",
    "failed_experiment",
    "methodology",
    "preference",
    "observation",
]


class ResearchMemoryCreate(BaseModel):
    """Validated input for one durable researcher-memory record."""

    model_config = ConfigDict(str_strip_whitespace=True)

    researcher_id: str = Field(
        min_length=1,
        max_length=120,
        description="Stable researcher/workspace identifier. Authentication is not included yet.",
    )
    memory_type: ResearchMemoryType
    topic: str = Field(min_length=1, max_length=240)
    content: str = Field(min_length=1, max_length=8000)
    reasoning: Optional[str] = Field(default=None, max_length=4000)
    source: Optional[str] = Field(default=None, max_length=500)
    occurred_at: Optional[datetime] = Field(
        default=None,
        description="When the research event happened, if known.",
    )
    tags: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("researcher_id", "topic", "content")
    @classmethod
    def reject_blank_required_strings(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("This field cannot be blank.")
        return value

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, tags: list[str]) -> list[str]:
        normalized = []
        seen = set()
        for tag in tags:
            clean_tag = tag.strip()
            if not clean_tag:
                continue
            if len(clean_tag) > 60:
                raise ValueError("Tags must be 60 characters or fewer.")
            key = clean_tag.casefold()
            if key not in seen:
                normalized.append(clean_tag)
                seen.add(key)
        return normalized


class ResearchMemorySearchRequest(BaseModel):
    """Input for explainable, keyword-based memory retrieval."""

    model_config = ConfigDict(str_strip_whitespace=True)

    researcher_id: str = Field(min_length=1, max_length=120)
    query: str = Field(min_length=1, max_length=1000)
    memory_type: Optional[ResearchMemoryType] = None
    top_k: int = Field(default=5, ge=1, le=20)

    @field_validator("researcher_id", "query")
    @classmethod
    def reject_blank_required_strings(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("This field cannot be blank.")
        return value
