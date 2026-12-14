import json

import httpx
import pytest

from app.services.tutor import MATERIAL, PROGRAM_PROMPT
from app.services.tutor_provider import ProviderFailure, TutorProvider
from app.verify_tutor_provider import check_reply, main


def provider(handler):
    return TutorProvider(
        "https://provider.example/v1/chat/completions", "test-model", "test-only-credential", "max_completion_tokens",
        transport=httpx.MockTransport(handler),
    )


def test_compatible_request_and_guard_receipt():
    def response(request):
        assert request.method == "POST" and request.url.scheme == "https"
        assert request.headers["Authorization"] == "Bearer test-only-credential"
        body = json.loads(request.content)
        assert body["model"] == "test-model" and body["max_completion_tokens"] == 512
        assert body["response_format"] == {"type": "json_object"}
        context = json.loads(body["messages"][1]["content"])
        assert context["public_input"] == [[5], 5]
        assert set(context) == {
            "statement", "stage", "candidate_risks", "public_input", "question_choices", "explanation_steps", "prediction_prompt",
        }
        material = MATERIAL["binary-search"][0]
        wording = {
            "question": material["questions"][0], "explanation": material["steps"][0], "prediction_prompt": PROGRAM_PROMPT,
        }
        return httpx.Response(200, json={"id": "adapter-fixture", "choices": [{"message": {"content": json.dumps(wording)}}]})

    report = check_reply(provider(response))
    assert report["source"] == "ai" and report["status"] == "passed"
    assert len(report["receipt_sha256"]) == 64 and "test-only-credential" not in str(report)


@pytest.mark.parametrize(("reply", "reason"), [
    (httpx.Response(401), "provider_auth"), (httpx.Response(429), "provider_rate_limited"),
    (httpx.Response(200, json={"choices": [{"message": {"content": "invalid"}}]}), "invalid_format"),
    (httpx.Response(200, content=b"a" * (16 * 1024 + 1)), "response_limit"),
])
def test_remote_failure_categories(reply, reason):
    with pytest.raises(ProviderFailure, match=reason):
        check_reply(provider(lambda _request: reply))


def test_transport_success_can_still_fall_back():
    material = MATERIAL["binary-search"][0]
    content = json.dumps({"question": material["questions"][0], "explanation": "while left <= right:", "prediction_prompt": PROGRAM_PROMPT})
    report = check_reply(provider(lambda _request: httpx.Response(200, json={"choices": [{"message": {"content": content}}]})))
    assert report["status"] == "guard_fallback" and report["source"] == "rules"
    assert "while left" not in str(report)


def test_opt_in_without_configuration_reports_pending(monkeypatch, capsys):
    monkeypatch.setenv("THINKFIRST_TUTOR_AI_ENABLED", "0")
    monkeypatch.setattr("sys.argv", ["verify_tutor_provider", "--live"])
    assert main() == 2
    assert json.loads(capsys.readouterr().out) == {"status": "pending_configuration", "outbound_request": False}
