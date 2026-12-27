from __future__ import annotations

import argparse
import asyncio
import json
import os
from datetime import datetime, timezone
from dotenv import load_dotenv
from pathlib import Path

from evaluation.metrics import evaluate_ranked_queries
from memory.embeddings import embed_memory_documents, embed_memory_query, embedding_model_name
from memory.semantic_ranking import rank_memory_candidates


load_dotenv()\n\nBASE_DIR = Path(__file__).resolve().parent
BENCHMARK_PATH = BASE_DIR / "memory_retrieval_benchmark.json"


async def run_evaluation(top_k: int = 3) -> dict:
    if not os.getenv("GEMINI_API_KEY"):
        raise RuntimeError("Set GEMINI_API_KEY before running the semantic retrieval benchmark.")

    benchmark = json.loads(BENCHMARK_PATH.read_text(encoding="utf-8"))
    memories = benchmark["memories"]
    queries = benchmark["queries"]
    vectors = await embed_memory_documents(memories)
    now = datetime.now(timezone.utc)

    indexed_memories = []
    for memory, vector in zip(memories, vectors):
        item = dict(memory)
        item["embedding"] = vector
        item["embedding_model"] = embedding_model_name()
        item["created_at"] = now
        indexed_memories.append(item)

    ranked_query_ids = []
    relevant_query_ids = []
    per_query = []

    for sample in queries:
        query_vector = await embed_memory_query(sample["query"])
        ranked, method = rank_memory_candidates(
            memories=indexed_memories,
            query=sample["query"],
            query_vector=query_vector,
            embedding_model=embedding_model_name(),
            now=now,
        )
        ranked_ids = [item["id"] for item in ranked[:top_k]]
        relevant_ids = sample["relevant_ids"]

        ranked_query_ids.append(ranked_ids)
        relevant_query_ids.append(relevant_ids)
        per_query.append({
            "query": sample["query"],
            "relevant_ids": relevant_ids,
            "ranked_ids": ranked_ids,
            "retrieval_method": method,
            "hit": bool(set(ranked_ids) & set(relevant_ids)),
        })

    metrics = evaluate_ranked_queries(
        ranked_query_ids,
        relevant_query_ids,
        k=top_k,
    )
    return {
        "benchmark": benchmark["name"],
        "model": embedding_model_name(),
        "dimensions": len(vectors[0]) if vectors else 0,
        "k": top_k,
        "metrics": metrics,
        "queries": per_query,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate semantic memory retrieval on synthetic labelled queries."
    )
    parser.add_argument("--top-k", type=int, default=3)
    args = parser.parse_args()

    result = asyncio.run(run_evaluation(top_k=args.top_k))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
