import sqlite3

DB_NAME = "recon.db"

# This create SQLite Database and tables
def get_connection():
    return sqlite3.connect(DB_NAME)

def create_tables():
    conn = get_connection()
    # cursor is a control object used to interact with DB.
    # It alows python script to execute SQL statements
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS queries (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   session_id TEXT, 
                   question TEXT,
                   answer TEXT,
                   created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                   )
            """)
    # session_id : Groups qns by user session

    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS citations (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   query_id INTEGER,
                   source TEXT,
                   page INTEGER,
                   chunk_text TEXT
                   )
                   """)
    # query_id: links to queries table (which qn)
    # source: PDF filename
    # page: page number in PDF
    # chunk_text: actual text chunk used
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS conversations (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   session_id TEXT,
                   role TEXT,
                   message TEXT,
                   created_at TIMESTAMP DEFAULT CURRENt_TIMESTAMP
                   )
                   """)
    # session_id: groups messages by session
    # role: user or assistant
    # message: actual message
    
    conn.commit()
    conn.close()