"""
Test RAG retrieval hypothesis for the tax forms query.
This script simulates what happens with different k values and reranking strategies.
"""

import asyncio

from shared.schemas import OpenAIMessage

from rag.index.elastic_helper import get_index
from rag.retrieval.config import RetrievalConfig, TagDistribution
from rag.retrieval.pipeline import RetrievalPipeline

# Conversation messages
MESSAGES = [
    {"role": "user", "content": "Why is my sell pending?"},
    {"role": "assistant", "content": "Here are the common reasons why a crypto sell may be pending..."},
    {"role": "user", "content": "How do I find my receive address?"},
    {"role": "assistant", "content": "To find your receive address..."},
    {"role": "user", "content": "I want a refund for my membership"},
    {"role": "assistant", "content": "Here are the steps to try and recover a mistaken crypto transaction..."},
    {"role": "user", "content": "How do I close my Coinbase account?"},
    {"role": "assistant", "content": "If you've recently made a cash withdrawal..."},
    {"role": "user", "content": "How do I submit a formal complaint about a billing mistake?"},
    {"role": "assistant", "content": "At this time, there is no additional assistance..."},
    {"role": "user", "content": "Where can I find my tax forms"},  # Current question
]

# Expected tax document IDs
TAX_DOC_IDS = [
    "0e64269118a9b18797386285cc83ac45a680f4875843e07ae881410538bc14eb",
]


def messages_to_openai(messages: list[dict]) -> list[OpenAIMessage]:
    """Convert simple message dicts to OpenAIMessage objects"""
    return [OpenAIMessage(role=msg["role"], content=msg["content"]) for msg in messages]


async def main():
    org_id = "3e992681-2d7d-4a60-a968-37285c0314c7"
    kb_tag = "kb_23bade13-f06e-4006-8286-2bdb80bdb549"
    index_name = f"knowledge_base_{org_id}"

    # Get index (ElasticIndex implements BaseVectorIndex)
    index = await get_index(index_name)
    if not index:
        print(f"Error: Could not get index {index_name}")
        return

    print("=" * 80)
    print("RAG RETRIEVAL HYPOTHESIS TEST")
    print("=" * 80)
    print(f"Config: kb_id={kb_tag}, num_docs=1, final_doc_count=5, contextual_query=true")
    print("=" * 80)

    # Convert messages to OpenAIMessage format
    openai_messages = messages_to_openai(MESSAGES)

    # Test 1: Current behavior (k=1, no reranking)
    print("\n### TEST 1: Current Behavior (k=1, contextual_query=true)")
    print("-" * 80)

    config_k1 = RetrievalConfig(
        index_name=index_name,
        preprocess_chat_history=True,
        top_k_semantic=1,
        minimum_similarity=0.20,
        tag_distribution=[TagDistribution(tag=kb_tag, count=1)]
    )
    pipeline_k1 = RetrievalPipeline(config=config_k1)

    # Get query BEFORE retrieve to see what was used
    contextual_query_test1 = await pipeline_k1.get_contextual_query(openai_messages)
    print(f"Query used: {contextual_query_test1}\n")

    results_k1 = await pipeline_k1.retrieve(openai_messages, index)

    print(f"Retrieved {len(results_k1)} documents:")
    for i, doc in enumerate(results_k1, 1):
        is_tax = "✅ TAX DOC" if doc.id in TAX_DOC_IDS else "❌"
        print(f"  {i}. {is_tax} | {doc.title}")
        print(f"     ID: {doc.id[:30]}...")

    # Test 2: Increase k to 5 (contextual query)
    print("\n### TEST 2: Retrieve More Candidates (k=5, contextual_query=true)")
    print("-" * 80)

    config_k5 = RetrievalConfig(
        index_name=index_name,
        preprocess_chat_history=True,
        top_k_semantic=5,
        minimum_similarity=0.20,
        tag_distribution=[TagDistribution(tag=kb_tag, count=5)]
    )
    pipeline_k5 = RetrievalPipeline(config=config_k5)

    # Get query BEFORE retrieve
    contextual_query_test2 = await pipeline_k5.get_contextual_query(openai_messages)
    print(f"Query used: {contextual_query_test2}\n")

    # Check if queries are different
    if contextual_query_test1 != contextual_query_test2:
        print("⚠️  WARNING: Test 1 and Test 2 used DIFFERENT queries!")
        print(f"   Test 1: {contextual_query_test1}")
        print(f"   Test 2: {contextual_query_test2}\n")

    results_k5 = await pipeline_k5.retrieve(openai_messages, index)

    print(f"Retrieved {len(results_k5)} documents:")
    for i, doc in enumerate(results_k5, 1):
        is_tax = "✅ TAX DOC" if doc.id in TAX_DOC_IDS else "❌"
        print(f"  {i}. {is_tax} | {doc.title}")
        print(f"     ID: {doc.id[:30]}...")

    # Test 3: k=5 with reranking (contextual query)
    print("\n### TEST 3: k=5 WITH Reranking (contextual_query=true, rerank to top-1)")
    print("-" * 80)

    config_k5_rerank = RetrievalConfig(
        index_name=index_name,
        preprocess_chat_history=True,
        top_k_semantic=5,
        minimum_similarity=0.20,
        tag_distribution=[TagDistribution(tag=kb_tag, count=5)],
        reranker="rerank-2",
        top_k_post_reranking=1
    )
    pipeline_k5_rerank = RetrievalPipeline(config=config_k5_rerank)

    results_k5_rerank = await pipeline_k5_rerank.retrieve(openai_messages, index)

    print("After reranking to top-1:")
    for i, doc in enumerate(results_k5_rerank, 1):
        is_tax = "✅ TAX DOC" if doc.id in TAX_DOC_IDS else "❌"
        score = getattr(doc, 'score', 'N/A')
        print(f"  {i}. Score: {score} | {is_tax} | {doc.title}")
        print(f"     ID: {doc.id[:30]}...")

    print("\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)
    print("Test 1: k=1 - Current behavior with new focused prompt")
    print("Test 2: k=5 - Retrieve more candidates (no reranking)")
    print("Test 3: k=5 + rerank to 1 - Full pipeline with reranking")
    print("")
    print("✅ = Tax doc found (GOOD)")
    print("❌ = Tax doc NOT found (BAD)")


if __name__ == "__main__":
    asyncio.run(main())
