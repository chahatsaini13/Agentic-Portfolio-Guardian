import pytest

from src.agents import investment_thesis_agent as ita


def test_live_path_uses_json_mode(monkeypatch):
    seen = {}

    def fake(prompt, **kw):
        seen.update(kw)
        return "{}"

    monkeypatch.setattr(ita, "call_llm", fake)
    ita.call_ollama("p")
    assert seen["json_mode"] is True


@pytest.mark.parametrize("status", ["HOLDS", "WEAKENING", "BROKEN", " holds "])
def test_valid_status_accepted(status):
    out = ita.parse_model_output('{"thesis_status": "%s"}' % status)
    assert out["thesis_status"] == status.strip().upper()


@pytest.mark.parametrize("raw", [
    '{"thesis_status": "INSUFFICIENT_DATA"}', '{"reasoning": "x"}', '["HOLDS"]', "not json",
])
def test_invalid_output_rejected(raw):
    assert ita.parse_model_output(raw)["thesis_status"] == "PARSE_ERROR"
