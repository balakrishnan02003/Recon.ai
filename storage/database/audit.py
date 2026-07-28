from database.db import get_connection

# Stores question + answer
def save_query(session_id,question,answer):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
    INSERT INTO queries(session_id,question,answer)
        VALUES(?,?,?)
    """, (session_id, question, answer))

    query_id = cursor.lastrowid
    
    conn.commit()
    conn.close()

    return query_id

# Stores citations
def save_citation(query_id, source, page, chunk_text):

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
    INSERT INTO citations(query_id,source,page,chunk_text)
    VALUES(?,?,?,?)
    """,(query_id,source,page,chunk_text))

    conn.commit()
    conn.close()
