import json

import pytest

from src.agents import verification_agent as va

DATA = '{"revenue_growth_pct": 11.2, "pe_ratio": 17.63, "market_cap": 11500000000000}'


@pytest.mark.parametrize("claim", [
    "Revenue grew 11.2%.", "Growth is about 11%.", "PE of 17.6 looks fair.",
    "Market cap is 11.5 trillion.", "Near its 52-week low.", "H-1B rules changed.",
])
def test_supported_numbers_pass(claim):
    assert va.unsupported_numbers(claim, DATA) == []


def test_invented_numbers_are_flagged():
    assert va.unsupported_numbers("Revenue grew 14% and PE is 22.", DATA) == ["14", "22"]


def _results():
    return {"thesis_agent": {
        "thesis_status": "HOLDS", "reasoning": "Revenue grew 30%. No recent news.", "key_changes": [],
        "evidence": {"thesis": "t", "fundamentals": {"revenue_growth_pct": 11.2}, "news": [],
                     "articles_fetched": 39, "articles_kept": 0}}}


def test_flags_and_counts_from_both_checks(monkeypatch):
    reply = {"unsupported": [{"section": "thesis", "claim": "No recent news", "why": "39 fetched"}]}
    monkeypatch.setattr(va, "call_llm", lambda *a, **k: json.dumps(reply))
    out = va.verify_holding("TCS.NS", _results())
    assert (out["status"], out["unsupported_count"]) == ("flagged", 2)
    assert [i["check"] for i in out["unsupported"]] == ["number", "critic"]


@pytest.mark.parametrize("reply", ["not json", "{}", '{"unsupported": "none"}'])
def test_bad_critic_reply_is_never_reported_as_passed(monkeypatch, reply):
    monkeypatch.setattr(va, "call_llm", lambda *a, **k: reply)
    results = _results()
    results["thesis_agent"]["reasoning"] = "Revenue grew 11.2%."
    out = va.verify_holding("TCS.NS", results)
    assert (out["status"], out["critic"]) == ("incomplete", "unavailable")


def test_nothing_to_check():
    assert va.verify_holding("TCS.NS", {})["status"] == "not_checked"


def test_fragments_are_thrown_away_and_not_reported_as_passed(monkeypatch):
    items = [{"section": "thesis", "claim": "The company", "why": "x"}] * 2
    monkeypatch.setattr(va, "call_llm", lambda *a, **k: json.dumps({"unsupported": items}))
    results = _results()
    results["thesis_agent"]["reasoning"] = "The company grew revenue 11.2%."
    out = va.verify_holding("TCS.NS", results)
    assert (out["status"], out["unsupported_count"], out["critic"]) == ("incomplete", 0, "unreliable")


def test_a_repeated_sentence_is_counted_once(monkeypatch):
    item = {"section": "thesis", "claim": "Demand for digital services keeps rising.", "why": "x"}
    monkeypatch.setattr(va, "call_llm", lambda *a, **k: json.dumps({"unsupported": [item, item]}))
    results = _results()
    results["thesis_agent"]["reasoning"] = "Demand for digital services keeps rising."
    assert va.verify_holding("TCS.NS", results)["unsupported_count"] == 1


def test_cut_off_decimals_are_accepted_but_wrong_ones_are_not():
    assert va.unsupported_numbers("PE is 17.56.", '{"pe_ratio": 17.56624}') == []
    assert va.unsupported_numbers("PE is 17.55.", '{"pe_ratio": 17.56624}') == ["17.55"]
