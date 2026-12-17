import re

from app.knowledge.k_hotels import get_k_hotels_knowledge
from app.knowledge.models import KnowledgeMatch, KnowledgeRecord

_TOKEN_PATTERN = re.compile(r"[a-z0-9@.+-]+")


def _tokens(value: str) -> set[str]:
    return {token for token in _TOKEN_PATTERN.findall(value.lower()) if len(token) > 1}


class VerifiedKnowledgeRepository:
    """Small deterministic retriever over explicitly approved property facts.

    This is an initial bounded retrieval adapter, not semantic search. It never
    fabricates a result when there is no lexical match.
    """

    def __init__(self, records: tuple[KnowledgeRecord, ...] | None = None) -> None:
        self._records = records if records is not None else get_k_hotels_knowledge()

    def search(self, query: str, limit: int = 3) -> list[KnowledgeMatch]:
        query_tokens = _tokens(query)
        if not query_tokens or limit < 1:
            return []

        matches: list[KnowledgeMatch] = []
        for record in self._records:
            searchable = _tokens(
                " ".join(
                    [record.title, record.content, record.category, *record.keywords]
                )
            )
            overlap = query_tokens & searchable
            if not overlap:
                continue
            score = len(overlap) / len(query_tokens)
            matches.append(KnowledgeMatch(record=record, score=score))

        matches.sort(key=lambda match: (-match.score, match.record.id))
        return matches[:limit]
