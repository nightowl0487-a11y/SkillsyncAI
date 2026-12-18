from main import _configured_cors_origins


def test_cors_includes_explicit_deployment_origins_and_local_defaults(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "https://portfolio.example.com, https://admin.example.com/")
    origins = _configured_cors_origins()

    assert "https://portfolio.example.com" in origins
    assert "https://admin.example.com" in origins
    assert "http://localhost:5173" in origins


def test_cors_ignores_wildcard_when_credentials_are_enabled(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "*")
    origins = _configured_cors_origins()

    assert "*" not in origins
    assert "https://skillsyncai-1-dx50.onrender.com" in origins
