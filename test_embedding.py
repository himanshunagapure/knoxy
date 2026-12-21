import logging

logging.basicConfig(level=logging.INFO)

from app.services.ai.embedding_service import embed_texts

print("Starting embedding test...", flush=True)

texts = [
    "Knoxy is an intelligent document management system."
]

print("Generating embeddings...", flush=True)

vectors = embed_texts(texts)

print("Embedding generated successfully!", flush=True)
print("Number of vectors:", len(vectors))
print("Vector dimensions:", len(vectors[0]))
print("First 5 values:", vectors[0][:5])