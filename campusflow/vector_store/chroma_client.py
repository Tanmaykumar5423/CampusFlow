from config import CHROMA_PERSIST_DIR, CHROMA_COLLECTION_NAME

_client     = None
_collection = None


def get_collection():
    global _client, _collection
    if _collection is not None:
        return _collection

    import chromadb
    from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

    _client = chromadb.PersistentClient(path=CHROMA_PERSIST_DIR)
    embed_fn = SentenceTransformerEmbeddingFunction(
        model_name="all-MiniLM-L6-v2"
    )
    _collection = _client.get_or_create_collection(
        name=CHROMA_COLLECTION_NAME,
        embedding_function=embed_fn,
        metadata={"hnsw:space": "cosine"},
    )
    return _collection


def upsert_notice(notice_id: str, text: str, metadata: dict):
    """Add or update a notice in the vector store."""
    col = get_collection()
    col.upsert(
        ids=[str(notice_id)],
        documents=[text],
        metadatas=[metadata],
    )
