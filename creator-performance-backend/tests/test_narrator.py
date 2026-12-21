import asyncio
import json

import pytest

from app.modules.module_c.config import Settings
from app.narrator import GeminiNarrator, narrate_report


def local_report():
    return {
        "status": "partial",
        "modules": {
            "A": {"status": "limited", "observations": [], "limitations": []},
            "B": {"status": "completed", "suggestions": [{"text": "Consider a related topic."}]},
            "C": {
                "status": "completed",
                "raw": {
                    "findings": [{"id": "measure_brightness", "metric": "brightness",
                                  "statement": "Brightness was measured locally."}],
                    "mobile_preview": "RAW_IMAGE_SENTINEL",
                },
                "explanations": [{"finding_id": "measure_brightness", "metric": "brightness",
                                  "text": "Check the mobile preview.", "source": "rules"}],
            },
            "D": {"status": "unavailable"},
            "E": {"status": "unavailable"},
        },
        "report": {
            "summary": "Thumbnail measurements and rule-based checks are available.",
            "recommended_actions": [{"action": "Inspect the image at mobile size.", "basis": "Module C rule",
                                     "evidence_ids": ["measure_brightness"]}],
            "limitations": ["This is an experimental diagnostic prototype."],
        },
    }


def test_narration_uses_one_allowlisted_request_and_preserves_local_evidence(tmp_path, monkeypatch):
    settings = Settings(_env_file=None, artifacts=tmp_path, writer="gemini", GEMINI_API_KEY="fake-key")
    report = local_report()
    calls = []

    async def transport(payload):
        calls.append(payload)
        return json.dumps({
            "summary": "The local thumbnail checks are ready for review.",
            "actions": [{"id": "action-0", "text": "Review the thumbnail at mobile size."}],
            "explanations": [{"id": "measure_brightness", "text": "Check how details look in the mobile preview."}],
        })

    monkeypatch.setattr("app.narrator.GeminiNarrator", lambda settings: GeminiNarrator(settings, transport=transport))

    async def run():
        return await narrate_report(report, settings, True)

    result = asyncio.run(run())
    assert len(calls) == 1
    payload_text = json.dumps(calls[0])
    assert "RAW_IMAGE_SENTINEL" not in payload_text
    assert "RAW_TITLE_SENTINEL" not in payload_text
    assert "RAW_TRANSCRIPT_SENTINEL" not in payload_text
    assert "fake-key" not in payload_text
    assert calls[0]["module_c"]["findings"][0]["id"] == "measure_brightness"
    assert result["report"]["summary"].startswith("The local thumbnail")
    assert result["report"]["recommended_actions"][0]["basis"] == "Module C rule"
    assert result["report"]["recommended_actions"][0]["evidence_ids"] == ["measure_brightness"]
    assert result["modules"]["C"]["raw"]["mobile_preview"] == "RAW_IMAGE_SENTINEL"
    assert result["modules"]["C"]["explanations"][0]["source"] == "gemini"
    assert result["report"]["summary_writer"]["provider"] == "gemini"


@pytest.mark.parametrize(
    ("writer", "key", "consent", "reason"),
    [
        ("gemini", "fake-key", False, "not_consented"),
        ("rules", "fake-key", True, "writer_disabled"),
        ("gemini", "", True, "missing_api_key"),
    ],
)
def test_narration_falls_back_without_calling_provider(tmp_path, writer, key, consent, reason, monkeypatch):
    settings = Settings(_env_file=None, artifacts=tmp_path, writer=writer, GEMINI_API_KEY=key)
    calls = []

    async def transport(payload):
        calls.append(payload)
        raise AssertionError("provider must not be called")

    monkeypatch.setattr("app.narrator.GeminiNarrator", lambda settings: GeminiNarrator(settings, transport=transport))

    result = asyncio.run(narrate_report(local_report(), settings, consent))
    assert result["report"]["summary_writer"]["reason"] == reason
    assert calls == []


def test_invalid_narration_falls_back_to_local_text(tmp_path):
    settings = Settings(_env_file=None, artifacts=tmp_path, writer="gemini", GEMINI_API_KEY="fake-key")

    async def transport(payload):
        return json.dumps({
            "summary": "The local thumbnail checks are ready for review.",
            "actions": [{"id": "wrong-id", "text": "Review the thumbnail at mobile size."}],
            "explanations": [],
        })

    async def run():
        return await GeminiNarrator(settings, transport=transport).write(
            {"local_summary": "Local summary."}, ["action-0"], [])

    parsed, status = asyncio.run(run())
    assert parsed is None
    assert status["reason"] == "invalid_output"


def test_quota_error_uses_local_fallback_and_sets_cooldown(tmp_path):
    settings = Settings(_env_file=None, artifacts=tmp_path, writer="gemini", GEMINI_API_KEY="fake-key")

    class QuotaError(Exception):
        code = 429
        response = type("Response", (), {"headers": {"retry-after": "90"}})()

    async def transport(payload):
        raise QuotaError("quota exceeded")

    async def run():
        return await GeminiNarrator(settings, transport=transport).write({"local_summary": "Local text."}, [], [])

    _, status = asyncio.run(run())
    assert status["reason"] == "quota_or_rate_limit"


def test_timeout_uses_local_fallback(tmp_path):
    settings = Settings(_env_file=None, artifacts=tmp_path, writer="gemini", GEMINI_API_KEY="fake-key",
                        writer_timeout_seconds=0.01)

    async def transport(payload):
        await asyncio.sleep(0.05)
        return "{}"

    async def run():
        return await GeminiNarrator(settings, transport=transport).write({"local_summary": "Local text."}, [], [])

    _, status = asyncio.run(run())
    assert status["reason"] == "timeout"
