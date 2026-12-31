import os
from pathlib import Path
import chromadb
from langchain_ollama import OllamaEmbeddings
from langchain_chroma import Chroma
from langchain_community.document_loaders import PyPDFDirectoryLoader, DirectoryLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document

DOCS_DIR = Path(os.getenv("DOCS_DIR", "/app/docs"))
COLLECTION_NAME = "support_kb"

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
CHROMA_HOST = os.getenv("CHROMA_HOST", "db")
CHROMA_PORT = int(os.getenv("CHROMA_PORT", "8000"))

embeddings = OllamaEmbeddings(
    model=OLLAMA_EMBED_MODEL,
    base_url=OLLAMA_BASE_URL,
)

def get_chroma_client():
    return chromadb.HttpClient(host=CHROMA_HOST, port=CHROMA_PORT)

def build_vectorstore() -> Chroma:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    documents = []

    documents.extend(PyPDFDirectoryLoader(str(DOCS_DIR)).load())
    documents.extend(
        DirectoryLoader(
            str(DOCS_DIR),
            glob="**/*.txt",
            loader_cls=TextLoader,
            loader_kwargs={"encoding": "utf-8"},
        ).load()
    )

    if not documents:
        documents = [
            Document(
                page_content=(
                    "Return Policy: Items can be returned within 30 days of delivery in unused condition. "
                    "Refunds are processed within 5 to 7 business days. "
                    "Shipping Policy: Standard shipping takes 3 to 5 business days."
                ),
                metadata={"source": "default_faq.txt"},
            )
        ]

    splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=80)
    chunks = splitter.split_documents(documents)

    client = get_chroma_client()
    return Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        client=client,
        collection_name=COLLECTION_NAME,
    )

def get_vectorstore() -> Chroma:
    client = get_chroma_client()
    existing = [c.name for c in client.list_collections()]
    if COLLECTION_NAME in existing:
        return Chroma(
            client=client,
            collection_name=COLLECTION_NAME,
            embedding_function=embeddings,
        )
    return build_vectorstore()

vectorstore = get_vectorstore()
retriever = vectorstore.as_retriever(search_kwargs={"k": 3})
