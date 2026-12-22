import requests
from bs4 import BeautifulSoup
from urllib.parse import urldefrag, urljoin, urlparse
from collections import deque
import rag
import server
import json

def ingest(lang):
    start_link = f"https://dgc.gov.kh/{lang}"
    queue = deque([start_link])
    visited = {start_link}


    while queue:
        current = queue.popleft()
        response = requests.get(current)
        soup = BeautifulSoup(response.content, "html.parser")

        text = scrape(soup)
        chunks = rag.chunker(text)

        for chunk in chunks:
            vector = rag.embedder(chunk)
            vector_json = json.dumps(vector)
            insert_chunk(current, chunk, vector_json)
        
        for tag in soup.find_all("a", href = True):
            clean_url = urldefrag(urljoin(current, tag["href"]))[0]


            parsed = urlparse(clean_url)

            if parsed[1] != "dgc.gov.kh":
                continue

            if clean_url not in visited:
                visited.add(clean_url)
                queue.append(clean_url)


def scrape(soup):
    tags = ['script', 'style', 'nav', 'footer', 'header', 'noscript']

    for tag in soup.find_all(tags):
        tag.decompose()

    clean_text = soup.get_text(separator=" ", strip=True)
    clean = rag.text_cleaner(clean_text)

    return clean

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
    ingest("en")