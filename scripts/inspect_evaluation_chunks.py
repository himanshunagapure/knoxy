from uuid import UUID

from app.repositories.mongo.chunk_repository import (
    get_document_chunks,
)


ORG_ID = UUID("39fd7910-8c5e-4199-8958-f051b6026224")

DOCUMENT_IDS = [
    UUID("a9410c07-6e1c-47bb-84b4-8d6326e0ea43"),
    UUID("4ef1c9be-9e6c-4954-bcc1-a5640e696585"),
]


def main():

    for document_id in DOCUMENT_IDS:

        chunks = get_document_chunks(
            org_id=ORG_ID,
            document_id=document_id,
        )

        print("\n" + "=" * 80)
        print(f"DOCUMENT ID: {document_id}")
        print(f"TOTAL CHUNKS: {len(chunks)}")
        print("=" * 80)

        for chunk in chunks:

            print("\nMongoDB Chunk ID:", chunk.get("_id"))
            print("Chunk Index:", chunk.get("chunk_index"))
            print("Text:")
            print(chunk.get("text", chunk.get("content", "")))
            print("-" * 80)


if __name__ == "__main__":
    main()