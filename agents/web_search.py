import os
from tavily import TavilyClient


def web_search(query: str, reason: str, max_results: int = 5) -> list[dict]:
    """
    Search Tavily and return normalized results.
    Prints what it's looking up, what URLs it found, and whether it succeeded.

    Returns list of {"title": str, "body": str, "href": str, "score": float}.
    """
    client = TavilyClient(api_key=os.environ["TAVILY_API_KEY"])
    response = client.search(query, max_results=max_results)
    raw = response.get("results", [])

    return [
        {
            "title": r.get("title", ""),
            "body": r.get("content", ""),
            "href": r.get("url", ""),
            "score": r.get("score", 0.0),
        }
        for r in raw
    ]
