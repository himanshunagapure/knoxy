
from app.services.ai.assistant_service import extract_citations_used


def test_extract_single_citation():
    answer = "The candidate knows Python [S1]."

    result = extract_citations_used(answer, source_count=2)

    assert result == [1]


def test_extract_grouped_citations():
    answer = """
    Microsoft Office [S1, S2].
    Google Workspace [S1, S2].
    Spanish [S2].
    """

    result = extract_citations_used(answer, source_count=2)

    assert result == [1, 2]


def test_extract_citations_ignores_invalid_sources():
    answer = "Python [S1, S5]."

    result = extract_citations_used(answer, source_count=2)

    assert result == [1]


def test_extract_citations_without_references():
    answer = "No relevant information was found."

    result = extract_citations_used(answer, source_count=2)

    assert result == []


def test_extract_citations_ignores_zero():
    answer = "Python [S0, S1]."

    result = extract_citations_used(answer, source_count=2)

    assert result == [1]
