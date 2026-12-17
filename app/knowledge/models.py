from pydantic import BaseModel, ConfigDict, Field


class KnowledgeRecord(BaseModel):
    """A hotel fact approved for use in guest-facing responses."""

    model_config = ConfigDict(frozen=True)

    id: str
    title: str
    content: str
    category: str
    keywords: frozenset[str] = Field(default_factory=frozenset)
    source_label: str


class KnowledgeMatch(BaseModel):
    """A retrieved fact with its source metadata and simple lexical score."""

    record: KnowledgeRecord
    score: float
