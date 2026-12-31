import pytest

from src import llm_client


class Resp:
    def __init__(self, status=200):
        self.status_code, self.headers = status, {"retry-after": "1"}

    def raise_for_status(self):
        pass

    def json(self):
        return {"choices": [{"message": {"content": "ok"}}]}


@pytest.fixture
def api_env(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "api")
    monkeypatch.setenv("LLM_API_BASE", "https://example.test/v1/")
    monkeypatch.setenv("LLM_API_KEY", "dummy")
    monkeypatch.setenv("LLM_MODEL", "m")


def test_api_request_shape(monkeypatch, api_env):
    seen = {}

    def post(url, **kw):
        seen.update(url=url, **kw)
        return Resp()

    monkeypatch.setattr(llm_client.requests, "post", post)
    assert llm_client.call_llm("p", json_mode=True, temperature=0, num_predict=5) == "ok"
    assert seen["url"] == "https://example.test/v1/chat/completions"
    assert seen["json"]["response_format"] == {"type": "json_object"}
    assert seen["json"]["max_tokens"] == 5


def test_api_retries_rate_limit(monkeypatch, api_env):
    replies = [Resp(429), Resp()]
    monkeypatch.setattr(llm_client.requests, "post", lambda url, **kw: replies.pop(0))
    monkeypatch.setattr(llm_client.time, "sleep", lambda s: None)
    assert llm_client.call_llm("p") == "ok"


def test_api_missing_settings(monkeypatch, api_env):
    monkeypatch.delenv("LLM_API_KEY")
    with pytest.raises(ValueError, match="LLM_API_KEY"):
        llm_client.call_llm("p")
