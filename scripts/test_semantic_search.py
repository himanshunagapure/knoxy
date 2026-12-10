from uuid import UUID

from app.services.ai.retrieval_service import (
    retrieve_semantic_chunks,
)


def main():
    org_id = UUID(
        input("Enter organization UUID: ").strip()
    )

    query = input("Enter your question: ").strip()

    results = retrieve_semantic_chunks(
        query=query,
        org_id=org_id,
        limit=5,
    )

    if not results:
        print("\nNo matching chunks found.")
        return

    print("\nSemantic search results")
    print("=" * 60)

    for index, result in enumerate(results, start=1):
        print(f"\nResult {index}")
        print("Document ID:", result["document_id"])
        print("Version:", result["version"])
        print("Chunk index:", result["chunk_index"])
        print("Similarity score:", round(result["score"], 4))
        print("\nText:")
        print(result["text"])
        print("-" * 60)


if __name__ == "__main__":
    main()
