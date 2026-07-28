from database.db import get_connection

# store conversation history
def save_message(session_id,role,message):

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
    INSERT INTO conversations(session_id,role,message)
    VALUES(?,?,?)
     """,(session_id,role,message))
    # Question mark let the values to be consider as values only. So, to avoid SQL injection attacks
    
    conn.commit()
    conn.close()

# Get Conversation History
def get_history(session_id, limit = 10):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
    SELECT role, message FROM conversations
    WHERE session_id = ? ORDER BY id DESC LIMIT ?
    """, (session_id, limit))

    rows = cursor.fetchall()
    conn.close()
    return rows[::-1]



