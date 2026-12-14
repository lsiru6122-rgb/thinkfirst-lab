"""Explicit, one-request provider acceptance using public exercise data only."""

import argparse
import json
from urllib.parse import urlsplit

from app.ast_guard.analysis import analyse, candidates
from app.ast_guard.leaks import guard
from app.catalog import catalog
from app.config import Settings
from app.services.tutor import MATERIAL, PROGRAM_PROMPT, SPEC_PROMPT, provider_context
from app.services.tutor_provider import ProviderFailure, TutorProvider


def check_reply(provider, stage: int = 1):
    problem = catalog["binary-search"]
    material = MATERIAL[problem.id][stage - 1]
    case = problem.public_cases[-1] if stage == 3 else problem.public_cases[0]
    prompt = SPEC_PROMPT if stage == 3 else PROGRAM_PROMPT
    risks = [
        {"rule_id": candidate.rule_id, "line": candidate.line}
        for candidate in candidates(analyse(problem.starter_code), problem.id, problem.function_name)
    ]
    context = provider_context(problem, stage, risks, case.args, material, prompt)
    reply = provider.generate_with_receipt(context)
    approved, reason = guard(problem.id, reply.wording, material["questions"], material["steps"], prompt, [])
    return {
        "status": "passed" if approved else "guard_fallback",
        "source": "ai" if approved else "rules",
        "guard_result": reason,
        "elapsed_ms": reply.elapsed_ms,
        "receipt_sha256": reply.receipt_hash,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Authorize one request to the configured provider")
    parser.add_argument("--stage", type=int, choices=(1, 2, 3), default=1, help="Select a public L1, L2 or L3 fixture")
    args = parser.parse_args()
    if not args.live:
        parser.error("An explicit --live flag is required")
    try:
        settings = Settings.load()
    except ValueError:
        print(json.dumps({"status": "invalid_configuration", "outbound_request": False}))
        return 2
    if not settings.tutor_ai_url:
        print(json.dumps({"status": "pending_configuration", "outbound_request": False}))
        return 2
    provider = TutorProvider(settings.tutor_ai_url, settings.tutor_ai_model, settings.tutor_ai_key, settings.tutor_ai_token_field)
    report = {
        "endpoint_host": urlsplit(provider.url).hostname, "model": provider.model,
        "fixture": f"public_binary_search_L{args.stage}", "outbound_request": True,
    }
    try:
        report.update(check_reply(provider, args.stage), transport="live_https")
    except ProviderFailure as error:
        report.update(status="failed", provider_result=str(error))
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
