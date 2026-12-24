"""Run one selected reranker only; use --language to exercise another route."""

import argparse

from app.services.ai.reranker_service import rerank_chunks, select_reranker_model

EXAMPLES = {
    "en": (
        "What are the technical skills?",
        "The candidate has experience with Python, FastAPI, PostgreSQL and machine learning.",
    ),
    "hi": (
        "इस दस्तावेज़ में कौन-सी जानकारी है?",
        "यह दस्तावेज़ Python, FastAPI, PostgreSQL और मशीन लर्निंग के अनुभव के बारे में है।",
    ),
    "mr": (
        "या दस्तऐवजात कोणती माहिती आहे?",
        "या दस्तऐवजात Python, FastAPI, PostgreSQL आणि मशीन लर्निंगचा अनुभव दिला आहे.",
    ),
    "unsupported": (
        "What does this document say?",
        "இந்த ஆவணம் பைதான் மற்றும் தரவுத்தளங்களைப் பற்றியது.",
    ),
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--language",
        choices=tuple(EXAMPLES),
        default="en",
        help="Run only the selected language route (default: en).",
    )
    args = parser.parse_args()

    query, passage = EXAMPLES[args.language]
    chunks = [
        {
            "document_id": f"reranker-check-{args.language}",
            "version": 1,
            "chunk_index": 0,
            "text": passage,
        }
    ]

    selected_model = select_reranker_model(query, chunks)
    print(f"Selected model: {selected_model}")
    results = rerank_chunks(query, chunks)

    if not results:
        raise RuntimeError("Reranker returned no results.")

    print(f"Score: {results[0]['reranker_score']}")
    print("Reranker verification successful.")


if __name__ == "__main__":
    main()
