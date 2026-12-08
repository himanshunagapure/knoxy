
from langchain_text_splitters import RecursiveCharacterTextSplitter
import tiktoken


CHUNK_SIZE = 500
CHUNK_OVERLAP = 50
ENCODING_NAME = "cl100k_base"


# Initialize tokenizer once.
tokenizer = tiktoken.get_encoding(ENCODING_NAME)


# Initialize LangChain splitter once.
text_splitter = RecursiveCharacterTextSplitter.from_tiktoken_encoder(
    encoding_name=ENCODING_NAME,
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    add_start_index=True,
)


def chunk_text(text: str) -> list[dict]:
    """
    Split extracted document text using LangChain.

    Returns chunk text and metadata.
    """

    if not text or not text.strip():
        return []

    documents = text_splitter.create_documents([text])

    chunks = []

    for index, document in enumerate(documents):

        chunk_content = document.page_content

        if not chunk_content.strip():
            continue

        token_count = len(
            tokenizer.encode(
                chunk_content,
                disallowed_special=(),
            )
        )

        chunks.append({
            "chunk_index": index,
            "text": chunk_content,
            "token_count": token_count,
            "start_index": document.metadata.get("start_index"),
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
