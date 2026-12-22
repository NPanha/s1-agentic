from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
import ollama
from pydantic import BaseModel
import sqlite3
import uuid
from datetime import datetime, timezone
import rag

app = FastAPI()
ai_prompt = '''You are a helpful assistant. Answer the user's question by combining:
1. The retrieved document context (when provided and relevant).
2. The conversation history.
3. Your own general knowledge if the context doesn't cover the question.

Prioritize the retrieved context for specific facts from the user's documents. Do not mention "Chunk 1" or "the provided context" unless helpful.'''


system_prompt = {"role" : "system", "content": ai_prompt}
num_ctx = 8192

class Prompt(BaseModel):
    prompt: str
    chat_id: str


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


connection = get_db()
init_db(connection)


@app.post('/chat')
def chat(req: Prompt):
    global num_ctx

    connection = get_db()
    cursor = connection.cursor()
    now = datetime.now(timezone.utc).isoformat()

    try: 
        cursor.execute("SELECT id, title FROM chats WHERE id = ?", (req.chat_id,))
        chat = cursor.fetchone()

        if chat is None:
            raise HTTPException(status_code=404, detail="Chat not found")

        value = (req.chat_id,'user', req.prompt, now)
        messages_query = "INSERT OR IGNORE into messages (chat_id, role, content, created_at) VALUES (?,?,?,?)"

        cursor.execute(messages_query, value)

        cursor.execute(
            "SELECT role, content FROM messages WHERE chat_id = ? ORDER BY id ASC",
            (req.chat_id,)
        )

        user_chunks = rag.retreiver(req.prompt)

        rows = cursor.fetchall()
        messages = [{"role": r["role"], "content": r["content"]} for r in rows]

        if len(messages) > 21:
            messages = messages[:1] + messages[-20:]

        if user_chunks:
            context = "\n\n".join(user_chunks)
            messages[-1]["content"] = (
            f"Relevant document context:\n{context}\n\n"
            f"Question: {messages[-1]['content']}"
            )
        
        res = ollama.chat(
            model="gemma4:12b",
            messages=messages,
            think=False,
            options={"num_ctx": num_ctx}
        
        )

        now = datetime.now(timezone.utc).isoformat()
        value = (req.chat_id,'assistant', res['message']['content'], now)
        messages_query = "INSERT OR IGNORE into messages (chat_id, role, content, created_at) VALUES (?,?,?,?)"
        
        cursor.execute(messages_query, value)
        
        total_token = (res.prompt_eval_count or 0)  + (res.eval_count or 0)

        new_title = chat["title"]

        if chat["title"] == "New chat":
            title = ollama.chat(
                        model="gemma4:12b",
                        messages=[{"role": "user", "content": f"Summarize this in 3 to 4 words only, no quotes or punctuation: {req.prompt}"}],
                        think=False,
                        options={"num_ctx": 512}
                    )

            new_title = title['message']['content'].strip()

        cursor.execute(
            "UPDATE chats SET title = ?, updated_at = ? WHERE id = ?",
            (new_title, now, req.chat_id)
        )
        connection.commit()
    
    finally:
        connection.close()

    return {"reply": res['message']['content'], "tokens_used": total_token, "title": new_title}

@app.post('/chats')
def new_chat():
    connection = get_db()
    cursor = connection.cursor()

    chat_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    chats_query = "INSERT OR IGNORE into chats (id, title, updated_at) VALUES (?,?,?)"
    chats_value = (chat_id, "New chat", now)

    cursor.execute(chats_query, chats_value)

    messages_query = "INSERT OR IGNORE into messages (chat_id, role, content, created_at) VALUES (?,?,?,?)"
    messages_value = (chat_id, 'system', system_prompt['content'], now)

    cursor.execute(messages_query, messages_value)

    connection.commit()
    connection.close()

    return {"chat_id": chat_id, "title": "New chat"}

@app.get('/chats')
def list_chats():
    connection = get_db()
    cursor = connection.cursor()

    query = "SELECT id, title, updated_at FROM chats ORDER BY updated_at DESC"
    cursor.execute(query)
    rows = cursor.fetchall()

    connection.close()

    return [dict(row) for row in rows]

@app.get('/chats/{chat_id}')
def show_chat(chat_id: str):
    connection = get_db()
    cursor = connection.cursor()

    try: 
        cursor.execute("SELECT id FROM chats WHERE id = ?", (chat_id,))
        chat = cursor.fetchone()

        if chat is None:
            raise HTTPException(status_code=404, detail="Chat not found")

        cursor.execute(
            "SELECT id, role, content, created_at FROM messages WHERE chat_id = ? AND role != 'system' ORDER BY id ASC",
            (chat_id,)
        )
        
        rows = cursor.fetchall()

    finally:
        connection.close()

    return [dict(row) for row in rows]

@app.delete("/chats/{chat_id}")
def delete_chat(chat_id: str):
    conn = get_db()
    try:
        cursor = conn.execute("DELETE FROM chats WHERE id = ?", (chat_id,))
        conn.commit()

        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Chat not found")

        return {"status": "deleted", "chat_id": chat_id}
    finally:
        conn.close()

app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")
