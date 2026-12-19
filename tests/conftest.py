import pytest


@pytest.fixture(autouse=True)
def no_live_model(monkeypatch):
    for name in ("BIC_LLM_BASE_URL", "BIC_LLM_MODEL", "BIC_LLM_KEY_ENV", "BIC_LLM_MIN_INTERVAL"):
        monkeypatch.delenv(name, raising=False)

    def forbidden(*args, **kwargs):
        pytest.fail("This test must not make an HTTP request")

    monkeypatch.setattr("bic.llm.urlopen", forbidden)
