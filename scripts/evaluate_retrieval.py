# This script calls your actual hybrid retrieval service and compares its returned chunks with the manually labelled relevant chunk IDs.
import json
from pathlib import Path
from uuid import UUID

from app.core.postgres import SessionLocal
from app.services.ai.hybrid_retrieval_service import (
    retrieve_hybrid_chunks,
)
from app.services.ai.evaluation_service import (
    evaluate_dataset,
)


DATASET_PATH = Path("data/rag_evaluation.json")


def main():

    with open(DATASET_PATH, "r", encoding="utf-8") as file:
        dataset = json.load(file)

    db = SessionLocal()

    examples = []

    try:
        for item in dataset:

            org_id = UUID(item["org_id"])

            chunks = retrieve_hybrid_chunks(
                db=db,
                org_id=org_id,
                query=item["question"],
            )

            retrieved_ids = [
                str(chunk["mongo_chunk_id"])
                for chunk in chunks
            ]

            examples.append({
                "retrieved": retrieved_ids,
                "relevant": item["relevant_chunks"],
            })

        report = evaluate_dataset(
            examples=examples,
            k=5,
        )

        print("\nKnoxy Retrieval Evaluation")
        print("=" * 45)
        print(json.dumps(report, indent=4))

    finally:
        db.close()


if __name__ == "__main__":
    main()
