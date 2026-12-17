from app.knowledge.models import KnowledgeRecord


K_HOTELS_KNOWLEDGE: tuple[KnowledgeRecord, ...] = (
    KnowledgeRecord(
        id="contact-phone",
        title="Reservations phone number",
        content="K Hotels reservations contact number is +256 777 846 000.",
        category="contact",
        keywords=frozenset(
            {"phone", "telephone", "call", "number", "contact", "reservation", "booking"}
        ),
        source_label="K Hotels project-approved contact details",
    ),
    KnowledgeRecord(
        id="contact-email",
        title="Reservations email",
        content="K Hotels reservations email address is reservations@khotels.ug.",
        category="contact",
        keywords=frozenset({"email", "mail", "contact", "reservation", "booking", "address"}),
        source_label="K Hotels project-approved contact details",
    ),
    KnowledgeRecord(
        id="website",
        title="Hotel website",
        content="The K Hotels website is khotels.ug.",
        category="contact",
        keywords=frozenset({"website", "web", "online", "site", "contact"}),
        source_label="K Hotels project-approved contact details",
    ),
    KnowledgeRecord(
        id="dining-overview",
        title="Dining outlets",
        content=(
            "K Hotels has three restaurants. The known restaurant names in the "
            "approved project information are Kurries Restaurant and K Rooftop. "
            "The available information does not include menus, opening hours, "
            "prices or the name of the third restaurant."
        ),
        category="dining",
        keywords=frozenset(
            {"restaurant", "restaurants", "dining", "food", "eat", "kurries", "rooftop"}
        ),
        source_label="K Hotels project-approved property information",
    ),
    KnowledgeRecord(
        id="linora-spa",
        title="Linora Spa",
        content=(
            "K Hotels has Linora Spa. The approved information available to this "
            "assistant does not include treatments, prices or operating hours."
        ),
        category="spa",
        keywords=frozenset({"spa", "linora", "treatment", "massage", "wellness"}),
        source_label="K Hotels project-approved property information",
    ),
)


def get_k_hotels_knowledge() -> tuple[KnowledgeRecord, ...]:
    """Return the immutable baseline facts approved for the initial demo."""

    return K_HOTELS_KNOWLEDGE
