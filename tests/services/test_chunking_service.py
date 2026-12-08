
from app.services.chunking_service import chunk_text


def test_chunk_text_returns_valid_start_indexes():
    text = (
        "Knoxy is a knowledge management platform. "
        "It processes documents and stores extracted information. "
    ) * 30

    chunks = chunk_text(text)

    assert len(chunks) > 1

    for index, chunk in enumerate(chunks):
        assert chunk["chunk_index"] == index
        assert chunk["text"].strip()
        assert chunk["token_count"] >= 0

        if chunk["start_index"] is not None:
            assert chunk["start_index"] >= 0


def test_chunk_start_indexes_are_found_in_original_text():
    text = (
        "This is a document containing information about Knoxy. "
        "Document processing creates smaller chunks for retrieval. "
    ) * 20

    chunks = chunk_text(text)

    for chunk in chunks:
        start_index = chunk["start_index"]

        if start_index is not None:
            extracted_text = text[
                start_index:start_index + len(chunk["text"])
            ]

            assert extracted_text == chunk["text"]
