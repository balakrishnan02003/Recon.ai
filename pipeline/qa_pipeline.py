import uuid
from rag.embeddings import create_embeddings
from rag.retriever import search as vector_search
from rag.llm import generate_answer
from storage.database.memory import save_message, get_history
from storage.database.audit import save_query, save_citation

from rag.bm25_search import BM25Retriever
from rag.hybrid_search import hybrid_search

def ask(question, session_id=None, bm25_instance=None):

    if session_id is None:
        session_id = str(uuid.uuid4())[:8]

    history = get_history(session_id)
    save_message(session_id, "user", question)

    if bm25_instance:
        bm25_results = bm25_instance.search(question)
    else:
        bm25_results = []

    query_embedding = create_embeddings(question)
    vector_results = vector_search(query_embedding)

    hybrid_results = hybrid_search(bm25_results, vector_results)

    context = "\n\n".join([r["text"] for r in hybrid_results])
    answer = generate_answer(question,context,history)

    save_message(session_id, "assistant",answer)
    query_id = save_query(session_id,question,answer)

    for r in hybrid_results:
        save_citation(
            query_id = query_id,
            source = r.get("source","unknown.pdf"),
            page =r["page"],
            chunk_text=r["text"]
        )

    return {
        "answer": answer,
        "session_id": session_id,
        "query_id":query_id
    }

