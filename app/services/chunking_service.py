
import logging

from langchain_text_splitters import RecursiveCharacterTextSplitter
import tiktoken


logger = logging.getLogger(__name__)


CHUNK_SIZE = 500
CHUNK_OVERLAP = 50
ENCODING_NAME = "cl100k_base"


# Initialize tokenizer once.
tokenizer = tiktoken.get_encoding(ENCODING_NAME)


# Initialize LangChain splitter once.
# We calculate start_index ourselves for more reliable positions.
text_splitter = RecursiveCharacterTextSplitter.from_tiktoken_encoder(
    encoding_name=ENCODING_NAME,
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    add_start_index=False,
)


def chunk_text(text: str) -> list[dict]:
    """
    Split extracted document text using LangChain.

    Returns:
        A list containing:
        - chunk_index
        - text
        - token_count
        - start_index
    """

    if not text or not text.strip():
        return []

    documents = text_splitter.create_documents([text])

    chunks = []
    search_from = 0

    for document in documents:

        chunk_content = document.page_content

        if not chunk_content.strip():
            continue

        token_count = len(
            tokenizer.encode(
                chunk_content,
                disallowed_special=(),
            )
        )

        # Find the chunk's position in the original text.
        start_index = text.find(chunk_content, search_from)

        if start_index == -1:
            # Do not store an invalid negative position.
            # None is accepted by the MongoDB repository.
            logger.warning(
                "Could not determine start_index for chunk %s.",
                len(chunks),
            )
            start_index = None
        else:
            # Search for the next chunk after this position.
            search_from = start_index + 1

        chunks.append({
            "chunk_index": len(chunks),
            "text": chunk_content,
            "token_count": token_count,
            "start_index": start_index,
        })

    return chunks


def count_tokens(text: str) -> int:
    """Count tokens using the configured encoding."""

    if not text:
        return 0

    return len(
        tokenizer.encode(
            text,
            disallowed_special=(),
        )
    )
