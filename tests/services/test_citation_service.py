
from app.services.ai.citation_service import validate_answer_citations


def test_valid_single_citation():
    result = validate_answer_citations(
        "Python is mentioned in the document [S1].",
        {"S1"},
    )

    assert result["citation_valid"] is True
    assert result["citations_used"] == [1]
    assert result["invalid_citations"] == []


def test_valid_grouped_citations():
    result = validate_answer_citations(
        "Python and FastAPI are mentioned [S1, S2].",
        {"S1", "S2"},
    )

    assert result["citation_valid"] is True
    assert result["citations_used"] == [1, 2]


def test_invalid_citation_is_detected():
    result = validate_answer_citations(
        "Python is mentioned [S1, S9].",
        {"S1"},
    )

    assert result["citation_valid"] is False
    assert result["invalid_citations"] == ["S9"]
    assert result["answer"] == "Python is mentioned [S1]."


def test_only_invalid_citation_is_removed():
    result = validate_answer_citations(
        "Python is mentioned [S9].",
        {"S1"},
    )

    assert result["citation_valid"] is False
    assert result["citations_used"] == []
    assert result["answer"] == "Python is mentioned."


def test_no_citations():
    result = validate_answer_citations(
        "The documents do not contain enough information.",
        {"S1"},
    )

    assert result["citation_valid"] is True
    assert result["citations_used"] == []
    assert result["citation_coverage"] == 0.0


def test_citation_coverage():
    answer = (
        "Python is mentioned in the document [S1]. "
        "The candidate has experience with FastAPI [S1]."
    )

    result = validate_answer_citations(
        answer,
        {"S1"},
    )

    assert result["citation_coverage"] == 1.0
