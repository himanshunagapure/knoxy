from app.services.ai.embedding_service import (
    embed_texts,
    embed_query,
)


def main():
    sample_texts = [
        "Knoxy is an enterprise knowledge management platform.",
        "Employees can upload and search company documents.",
        "Something like Google Drive with AI search features.",
    ]

    vectors = embed_texts(sample_texts)

    print("Number of embeddings:", len(vectors))
    print("Vector dimensions:", len(vectors[0]))

    question = "What is Knoxy used for?"

    query_vector = embed_query(question)

    print("Query vector dimensions:", len(query_vector))

    print("BGE-M3 model test successful!")


if __name__ == "__main__":
    main()