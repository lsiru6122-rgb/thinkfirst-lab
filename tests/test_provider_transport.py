import json

import httpx
import pytest

from app.catalog import catalog
from app.config import Settings
from app.services.store import Store
from app.services.tutor import MATERIAL, PROGRAM_PROMPT, SPEC_PROMPT, Tutor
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
        assert context["candidate_risks"] == [{"rule_id": "binary.closed-interval", "line": 4}]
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


@pytest.mark.parametrize("stage", [1, 2, 3])
def test_gemini_payload_for_each_public_fixture(stage):
    problem = catalog["binary-search"]
    model = "gemini-3.5-flash-lite"
    url = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    prompt = SPEC_PROMPT if stage == 3 else PROGRAM_PROMPT

    def response(request):
        assert str(request.url) == url
        assert request.headers["Authorization"] == "Bearer fixture-key"
        body = json.loads(request.content)
        assert body["model"] == model and body["max_tokens"] == 512
        assert body["response_format"] == {"type": "json_object"}
        context = json.loads(body["messages"][1]["content"])
        case = problem.public_cases[-1] if stage == 3 else problem.public_cases[0]
        assert context["stage"] == f"L{stage}" and context["public_input"] == case.args
        assert context["candidate_risks"] == [{"rule_id": "binary.closed-interval", "line": 4}]
        return httpx.Response(200, headers={"x-request-id": "simulated-gemini"}, json={
            "choices": [{"message": {"content": json.dumps({
                "question": context["question_choices"][1],
                "explanation": context["explanation_steps"][0],
                "prediction_prompt": prompt,
            })}}],
        })

    adapter = TutorProvider(url, model, "fixture-key", transport=httpx.MockTransport(response))
    report = check_reply(adapter, stage)
    assert report["source"] == "ai" and report["guard_result"] == "accepted"
    assert len(report["receipt_sha256"]) == 64


def test_tutor_uses_current_risk_and_counterexample_without_sending_answers(tmp_path):
    def response(request):
        context = json.loads(json.loads(request.content)["messages"][1]["content"])
        assert context["stage"] == "L2" and context["public_input"] == [[11], 11]
        assert context["candidate_risks"] == [{"rule_id": "binary.closed-interval", "line": 7}]
        assert "private source canary" not in request.content.decode()
        assert {"actual", "expected", "answer", "code", "student_id"}.isdisjoint(context)
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({
            "question": context["question_choices"][1],
            "explanation": context["explanation_steps"][0],
            "prediction_prompt": PROGRAM_PROMPT,
        })}}]})

    database = tmp_path / "unused.sqlite3"
    tutor = Tutor(Store(database), Settings(database=database))
    tutor.provider = provider(response)
    evidence = {
        "risks": [{"rule_id": "binary.closed-interval", "line": 7, "source": "private source canary"}],
        "public": [],
        "counterexample": {"args": [[11], 11], "status": "failed", "actual": -1, "expected": 0},
    }
    payload, answer, reason = tutor.hint_content(catalog["binary-search"], 2, evidence, [])
    assert payload["source"] == "ai" and payload["input_kind"] == "sandbox_counterexample"
    assert payload["question"] == MATERIAL["binary-search"][1]["questions"][1]
    assert answer == -1 and reason == "accepted"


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


def test_settings_accept_api_only_mounted_credential(monkeypatch, tmp_path):
    credential = tmp_path / "mounted-key"
    credential.write_text("local-file-test-fixture\n")
    monkeypatch.setenv("THINKFIRST_TUTOR_AI_ENABLED", "1")
    monkeypatch.setenv("THINKFIRST_TUTOR_AI_URL", "https://provider.example/v1/chat/completions")
    monkeypatch.setenv("THINKFIRST_TUTOR_AI_MODEL", "test-model")
    monkeypatch.setenv("THINKFIRST_TUTOR_AI_KEY", "")
    monkeypatch.setenv("THINKFIRST_TUTOR_AI_KEY_FILE", str(credential))
    settings = Settings.load()
    assert settings.tutor_ai_key == "local-file-test-fixture"
    assert settings.tutor_ai_key not in repr(settings)

    monkeypatch.setenv("THINKFIRST_TUTOR_AI_ENABLED", "0")
    credential.unlink()
    settings = Settings.load()
    assert not settings.tutor_ai_key and not settings.tutor_ai_url


def test_tutor_keeps_local_rules_when_provider_quota_is_exhausted(tmp_path):
    database = tmp_path / "unused.sqlite3"
    tutor = Tutor(Store(database), Settings(database=database))
    tutor.provider = provider(lambda _request: httpx.Response(429))
    evidence = {"risks": [], "public": [], "counterexample": None}
    hint, _, reason = tutor.hint_content(catalog["binary-search"], 1, evidence, [])
    assert hint["source"] == "rules"
    assert hint["question"] == MATERIAL["binary-search"][0]["questions"][0]
    assert reason == "provider_rate_limited"
