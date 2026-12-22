import sqlite3

def get_db():
    connection = sqlite3.connect('data.db')
    cursor = connection.cursor()

    cursor.execute('''
        PRAGMA foreign_keys = ON
    ''')

    cursor.execute('''
        PRAGMA foreign_keys;
    ''')

    answer = cursor.fetchone()

    if answer[0] != 1:
        raise RuntimeError("PRAGMA foreign keys are not on")

    connection.row_factory = sqlite3.Row

    return connection

def init_db(connection):

    cursor = connection.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS chats(
            id text primary key NOT NULL,
            title text NOT NULL,
            updated_at text NOT NULL
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS messages(
            id integer primary key AUTOINCREMENT,
            chat_id text NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
            role text NOT NULL,
            content text NOT NULL,
            created_at text NOT NULL
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS knowledge_chunks(
            id integer primary key AUTOINCREMENT,
            source text NOT NULL,
            content text NOT NULL,
            embedding text NOT NULL,
            UNIQUE(source, content)
        )
    ''')
    connection.commit()
    connection.close()