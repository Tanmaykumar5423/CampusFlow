from vector_store.chroma_client import get_collection
from typing import Optional


def search_noticeboard(query: str, n_results: int = 5) -> str:
    """
    Performs semantic similarity search over campus noticeboard posts
    stored in ChromaDB. Returns top-N matching notices with metadata.
    """
    collection = get_collection()

    try:
        results = collection.query(
            query_texts=[query],
            n_results=n_results,
            include=["documents", "metadatas", "distances"],
        )
    except Exception as e:
        return f"Error querying noticeboard vector store: {str(e)}"

    if not results or "documents" not in results or not results["documents"] or not results["documents"][0]:
        return "No relevant notices found on the noticeboard for that query."

    output = []
    for doc, meta, dist in zip(
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0],
    ):
        # Cosine distance ranges from 0 to 2; similarity can be calculated
        relevance = round((1 - dist) * 100, 1)
        output.append(
            f"[{relevance}% match] {meta.get('title', 'Notice')} "
            f"(Posted: {meta.get('date', 'Unknown')}, "
            f"Category: {meta.get('category', 'General')})\n{doc}"
        )

    return "\n\n".join(output)
