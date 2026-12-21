
import re
from typing import Any


CITATION_PATTERN = re.compile(r"\[([^\]]*)\]")
SOURCE_PATTERN = re.compile(r"\bS(\d+)\b")

def _normalize_removed_citation_spacing(text: str) -> str:
    # Remove spaces left before punctuation when a trailing citation marker is removed.
    text = re.sub(r"\s+([.,;:!?])", r"\1", text)
    # Collapse accidental multiple spaces on the same line without affecting newlines.
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()

def validate_answer_citations(
    answer: str,
    valid_source_ids: set[str],
) -> dict[str, Any]:
    """
    Validate citation references against sources supplied to Gemini.

    This validates source identity, not factual entailment.

    Example:
        [S1]       -> valid if S1 exists
        [S1, S2]   -> valid if both exist
        [S99]      -> invalid if S99 was not supplied
    """

    used_sources: set[str] = set()
    invalid_sources: set[str] = set()

    for match in CITATION_PATTERN.finditer(answer):

        group = match.group(1)

        source_numbers = SOURCE_PATTERN.findall(group)

        for number in source_numbers:

            source_id = f"S{number}"

            if source_id in valid_source_ids:
                used_sources.add(source_id)
            else:
                invalid_sources.add(source_id)

    # Remove invalid source markers from the displayed answer.
    def sanitize_citation(match: re.Match) -> str:
        group = match.group(1)
        numbers = SOURCE_PATTERN.findall(group)

        valid = [
            f"S{number}"
            for number in numbers
            if f"S{number}" in valid_source_ids
        ]

        if not valid:
            return ""

        return "[" + ", ".join(valid) + "]"

    sanitized_answer = CITATION_PATTERN.sub(
        sanitize_citation,
        answer,
    )
    sanitized_answer = _normalize_removed_citation_spacing(sanitized_answer)
    # Estimate citation coverage at sentence level.
    # This is a coverage metric, not a factual correctness score.
    sentences = re.split(
        r"(?<=[.!?])\s+",
        sanitized_answer.strip(),
    )

    claim_sentences = [
        sentence
        for sentence in sentences
        if len(sentence.strip()) > 15
    ]

    cited_sentences = [
        sentence
        for sentence in claim_sentences
        if CITATION_PATTERN.search(sentence)
    ]

    coverage = (
        len(cited_sentences) / len(claim_sentences)
        if claim_sentences
        else 0.0
    )

    return {
        "answer": sanitized_answer.strip(),
        "citations_used": sorted(
            int(source_id[1:])
            for source_id in used_sources
        ),
        "invalid_citations": sorted(invalid_sources),
        "citation_valid": len(invalid_sources) == 0,
        "citation_coverage": round(coverage, 4),
        "claim_sentence_count": len(claim_sentences),
        "cited_sentence_count": len(cited_sentences),
    }
