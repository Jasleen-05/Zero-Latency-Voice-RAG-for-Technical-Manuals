import asyncio

# lightweight heuristic rewrite (replace with LLM if needed)

async def rewrite_query(history: list[str], query: str) -> str:

    if not history:
        return query

    last = history[-1]

    # handle followups like "what about the second one?"
    if "second" in query.lower():
        return f"{last}. Follow up: {query}"

    return query