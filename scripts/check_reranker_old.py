from app.services.ai.reranker_service import rerank_chunks


def main():

    query = "What are the technical skills?"

    chunks = [
        {
            "document_id": "test-doc-1",
            "version": 1,
            "chunk_index": 0,
            "text": (
                "The candidate has experience with Python, "
                "FastAPI, PostgreSQL and machine learning."
            ),
        },
        {
            "document_id": "test-doc-2",
            "version": 1,
            "chunk_index": 0,
            "text": (
                "The candidate enjoys travelling and reading books."
            ),
        },
    ]

    results = rerank_chunks(
        query=query,
        chunks=chunks,
    )

    print("\nReranker verification")
    print("=" * 50)

    for index, result in enumerate(results, start=1):
        print(f"\nResult {index}")
        print("Score:", result["reranker_score"])
        print("Text:", result["text"])

    if not results:
        raise RuntimeError("Reranker returned no results.")

    print("\nReranker test successful!")


if __name__ == "__main__":
    main()