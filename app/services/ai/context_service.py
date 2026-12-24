'''
previously, the assistant returned sources for every selected chunk
even if the LLM context-size limit prevented some chunks from being sent to Gemini.

Now, the context builder assigns citation IDs only to chunks actually included in the context.
'''


from typing import Any

from app.core.config import settings


def build_llm_context(
    chunks: list[dict[str, Any]],
) -> tuple[str, list[dict[str, Any]]]:
    """
    Build the exact context sent to Gemini.

    Returns:
        context: Formatted document context.
        included_chunks: Only chunks actually included.

    Citation IDs are assigned here so the context and API
    source references always use the same numbering.
    """

    context_parts: list[str] = []
    included_chunks: list[dict[str, Any]] = []

    total_chars = 0
    max_chars = settings.rag_max_context_chars

    for chunk in chunks:

        text = chunk.get("text", "").strip()

        if not text:
            continue

        facts = chunk.get("graph_facts")
        if facts:
            lines = "\n".join(
                f"- {f['source']} {f['relation']} {f['target']}" for f in facts
            )
            text = f"Relationships:\n{lines}\n\n{text}"

        source_number = len(included_chunks) + 1
        citation_id = f"S{source_number}"

        header = (
            f"[{citation_id}]\n"
            f"Document: {chunk['title']}\n"
            f"Document ID: {chunk['document_id']}\n"
            f"Version: {chunk['version']}\n"
            f"Chunk: {chunk['chunk_index']}\n"
            f"Content:\n"
        )

        separator = "\n\n" if context_parts else ""
        available_chars = max_chars - total_chars - len(separator) - len(header)

        if available_chars <= 0:
            break

        # Truncate the final chunk if necessary.
        included_text = text[:available_chars]

        source_block = header + included_text

        context_parts.append(source_block)

        included_chunks.append({
            **chunk,
            "citation_id": citation_id,
            "context_text": included_text,
        })

        total_chars += len(separator) + len(source_block)

        if len(included_text) < len(text):
            break

    return "\n\n".join(context_parts), included_chunks
