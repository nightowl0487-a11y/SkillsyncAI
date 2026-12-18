from unittest.mock import Mock

import pytest

from ai import main_docloader


def test_embedding_documents_uses_an_isolated_store_per_call(monkeypatch):
    created = []

    class FakeLoader:
        def __init__(self, path):
            self.path = path

        def load(self):
            return [Mock(page_content="private resume text")]

    class FakeSplitter:
        def __init__(self, **kwargs):
            pass

        def split_documents(self, documents):
            return documents

    class FakeChroma:
        @classmethod
        def from_documents(cls, **kwargs):
            created.append(kwargs)
            store = Mock()
            store.as_retriever.return_value = object()
            return store

    monkeypatch.setattr(main_docloader, "API_KEY", "test-key")
    monkeypatch.setattr(main_docloader, "GoogleGenerativeAIEmbeddings", lambda **kwargs: object())
    monkeypatch.setattr(main_docloader, "PyPDFLoader", FakeLoader)
    monkeypatch.setattr(main_docloader, "RecursiveCharacterTextSplitter", FakeSplitter)
    monkeypatch.setattr(main_docloader, "Chroma", FakeChroma)

    first = main_docloader.embedding_documents(b"%PDF-1.4 first")
    second = main_docloader.embedding_documents(b"%PDF-1.4 second")

    assert first is not second
    assert len(created) == 2
    assert created[0]["collection_name"] != created[1]["collection_name"]
    assert "persist_directory" not in created[0]
    assert "persist_directory" not in created[1]


def test_embedding_documents_rejects_non_pdf_before_embedding(monkeypatch):
    monkeypatch.setattr(
        main_docloader,
        "GoogleGenerativeAIEmbeddings",
        lambda **kwargs: pytest.fail("Embedding client should not be initialized"),
    )

    with pytest.raises(ValueError, match="valid PDF"):
        main_docloader.embedding_documents(b"not a PDF")
