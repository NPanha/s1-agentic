from langchain_text_splitters import RecursiveCharacterTextSplitter
import sqlite3
import numpy as np
import json
import ollama
import db


def text_cleaner(text: str)-> str:
    return text.replace("\u200b", "")

def chunker(text: str)-> list[str]:

    splitter = RecursiveCharacterTextSplitter(
        chunk_size = 1000,
        chunk_overlap = 150,
        separators=[""]
    )

    chunk_text = splitter.split_text(text)

    return chunk_text

def embedder(text: str):
    
    response = ollama.embed(model="bge-m3", input=text)

    return response["embeddings"][0]

def retreiver(prompt: str, k: int = 3, min_score: float = 0.4)-> list[str]:

    prompt_clean = text_cleaner(prompt)
    prompt_vector = embedder(prompt_clean)
    prompt_np = np.array(prompt_vector)

    connection = None
    try:
        connection = sqlite3.connect("data.db")
        cursor = connection.cursor()

        cursor.execute('''SELECT content, embedding from knowledge_chunks''')
        rows = cursor.fetchall()

        if len(rows) == 0:
            return []

    finally:
        connection.close()

    chunk_prompt = np.linalg.norm(prompt_np)
    if chunk_prompt == 0:
        return []

    answer = []

    for content, embedding in rows:  

        embedding_json = json.loads(embedding)
        embedding_np = np.array(embedding_json)
        embedding_chunk = np.linalg.norm(embedding_np)
        if embedding_chunk == 0:
            continue

        score = np.dot(prompt_np, embedding_np) / (chunk_prompt * embedding_chunk)

        if score > min_score:
            answer.append((score, content))

    answer.sort(key=lambda x: x[0], reverse=True)
    k_answer = answer[:k]

    return [content for score, content in k_answer]

def insert_chunk(source, content, embedding):

    query = "INSERT OR IGNORE into knowledge_chunks (source, content, embedding) VALUES(?,?,?)"
    value = (source, content, embedding)

    connection = db.get_db()
    try:
        cursor = connection.cursor()

        cursor.execute(query, value)
        connection.commit()
    finally:
        connection.close()


def loop_chunk(chunks, source):
    for chunk in chunks:
        vector = embedder(chunk)
        vector_json = json.dumps(vector)
        insert_chunk(source, chunk, vector_json)
