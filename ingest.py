from pathlib import Path
from docx import Document
from pypdf import PdfReader
import pandas as pd
import rag 
import server
import json

def load_files(file:str):
    read_type = [".txt", ".md", ".csv", ".json", ".py", ".js"]
    file_type = Path(file).suffix.lower()

        
    if file_type in read_type:
        with open(file, mode= "r",encoding="utf-8") as f:
            return f.read()
    elif file_type == ".docx":
        whole_content = []
        render = Document(file)
        for para in render.paragraphs:
            if para.text.strip():
                whole_content.append(para.text)

        return "\n".join(whole_content)
    elif file_type == ".pdf":
        whole_content = []
        render = PdfReader(file)
        for page in render.pages:
            text = (page.extract_text() or "").strip()
            if text:
                whole_content.append(text)

        return "\n".join(whole_content)

    elif file_type == ".xlsx":
        df = pd.read_excel(file)
        df = df.dropna(how="all").dropna(axis=1, how="all").fillna("")

        md = df.to_markdown(index=False)

        return md
    else:
        return ""


def ingest(directory: str):
    main_dir = Path(directory)

    for file in main_dir.iterdir():
        #not a file
        if not file.is_file():
            continue

        file_text = load_files(file)
        # no text
        if not file_text.strip():
            continue

        file_clean = rag.text_cleaner(file_text)
        file_chunks = rag.chunker(file_clean)

        for chunk in file_chunks:
            vector = rag.embedder(chunk)
            vector_json = json.dumps(vector)
            insert_chunk(str(file), chunk, vector_json)



def insert_chunk(source, content, embedding):

    query = "INSERT OR IGNORE into knowledge_chunks (source, content, embedding) VALUES(?,?,?)"
    value = (source, content, embedding)

    connection = server.get_db()
    try:
        cursor = connection.cursor()

        cursor.execute(query, value)
        connection.commit()
    finally:
        connection.close()


if __name__ == "__main__":
    ingest("docs")
    
