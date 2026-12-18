"""Build an isolated, request-scoped retriever for one uploaded resume.

The vector store is intentionally in-memory: no shared local collection is
deleted or reused between users or concurrent requests.
"""
from uuid import uuid4

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_community.document_loaders import PyPDFLoader
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
import os
import tempfile


load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")


def embedding_documents(data: bytes):
    """Return a retriever containing only the supplied PDF's content."""
    if not data or not data.startswith(b"%PDF-"):
        raise ValueError("A valid PDF document is required")

    if not API_KEY:
        raise RuntimeError("GEMINI_API_KEY or GOOGLE_API_KEY is not configured")

    embedding = GoogleGenerativeAIEmbeddings(
        model="models/gemini-embedding-2",
        google_api_key=API_KEY,
    )

    pdf_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as pdf_file:
            pdf_file.write(data)
            pdf_path = pdf_file.name

        loader = PyPDFLoader(pdf_path)
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
        )
        documents = splitter.split_documents(loader.load())
    finally:
        if pdf_path and os.path.exists(pdf_path):
            os.unlink(pdf_path)

    if not documents:
        raise ValueError("The uploaded PDF contains no readable text")

    vector_store = Chroma.from_documents(
        documents=documents,
        embedding=embedding,
        collection_name=f"resume-{uuid4().hex}",
    )
    return vector_store.as_retriever(
        search_type="similarity",
        search_kwargs={"k": 5},
    )
