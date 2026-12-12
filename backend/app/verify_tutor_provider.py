"""Explicit, one-request provider acceptance using public exercise data only."""

import argparse
import json
from urllib.parse import urlsplit

from app.ast_guard.leaks import guard
from app.catalog import catalog
from app.config import Settings
from app.services.tutor import MATERIAL, PROGRAM_PROMPT, provider_context
from app.services.tutor_provider import ProviderFailure, TutorProvider


def check_reply(provider):
    problem = catalog["binary-search"]
    material = MATERIAL[problem.id][0]
    case = problem.public_cases[0]
    context = provider_context(problem, 1, [], case.args, material, PROGRAM_PROMPT)
    reply = provider.generate_with_receipt(context)
    approved, reason = guard(problem.id, reply.wording, material["questions"], material["steps"], PROGRAM_PROMPT, [])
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
    if not parser.parse_args().live:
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
    report = {"endpoint_host": urlsplit(provider.url).hostname, "model": provider.model, "fixture": "public_binary_search_L1"}
    try:
        report.update(check_reply(provider), transport="live_https")
    except ProviderFailure as error:
        report.update(status="failed", provider_result=str(error))
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
