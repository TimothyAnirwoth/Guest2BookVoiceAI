from app.knowledge.repository import VerifiedKnowledgeRepository


def test_retrieves_approved_reservations_contact_details() -> None:
    repository = VerifiedKnowledgeRepository()

    matches = repository.search("What is the reservations phone number?")

    assert matches
    assert any("+256 777 846 000" in match.record.content for match in matches)


def test_retrieves_known_dining_facts_without_inventing_missing_details() -> None:
    repository = VerifiedKnowledgeRepository()

    matches = repository.search("Tell me about the restaurants and dining.")

    assert matches
    dining = next(match.record.content for match in matches if match.record.id == "dining-overview")
    assert "three restaurants" in dining
    assert "Kurries Restaurant" in dining
    assert "K Rooftop" in dining
    assert "does not include menus" in dining


def test_unknown_room_availability_returns_no_knowledge() -> None:
    repository = VerifiedKnowledgeRepository()

    assert repository.search("Do you have rooms available next weekend?") == []


def test_search_is_case_insensitive_and_respects_limit() -> None:
    repository = VerifiedKnowledgeRepository()

    matches = repository.search("LINORA SPA treatments", limit=1)

    assert len(matches) <= 1
    assert matches[0].record.id == "linora-spa"
