from duckduckgo_search import DDGS
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("duckduckgo-search")


@mcp.tool()
def search(query: str) -> str:
    """Search the web using DuckDuckGo."""

    with DDGS() as ddgs:
        results = list(ddgs.text(query, max_results=5))

    if not results:
        return "No results found."

    output = []

    for i, r in enumerate(results, 1):
        output.append(
            f"""{i}.
Title: {r.get('title')}
URL: {r.get('href')}
Snippet: {r.get('body')}
"""
        )

    return "\n".join(output)


if __name__ == "__main__":
    mcp.run()
