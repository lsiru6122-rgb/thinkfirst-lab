import time
from collections import OrderedDict
from dataclasses import asdict
from hashlib import sha256
from threading import Lock

from app.ast_guard.analysis import AnalysisLimit, analyse, candidates
from app.ast_guard.normalization import normalized_hash
from app.catalog import catalog
from app.errors import AppError

CACHE_TTL = 120
CACHE_SIZE = 32
STARTERS = {problem_id: normalized_hash(analyse(problem.starter_code).tree) for problem_id, problem in catalog.items()}


class RecentResults:
    def __init__(self):
        self.results = OrderedDict()
        self.lock = Lock()

    def get(self, key):
        with self.lock:
            item = self.results.get(key)
            if item and item[0] > time.monotonic():
                return item[1]
        raise AppError(409, "RESULT_RECORDED", "此請求已記入學習歷程，請使用新的執行請求。")

    def add(self, key, result):
        now = time.monotonic()
        with self.lock:
            while self.results and (next(iter(self.results.values()))[0] <= now or len(self.results) >= CACHE_SIZE):
                self.results.popitem(last=False)
            self.results[key] = (now + CACHE_TTL, result)


def evaluate(state, actor, session_id, request, mode):
    session = state.store.get_session(session_id, actor)
    problem = catalog[session["problem_id"]]
    if session["problem_version"] != problem.version:
        raise AppError(409, "PROBLEM_UPDATED", "題目版本已更新，請另開練習。")
    traced = request.trace_case_id or problem.trace_case_id
    if traced not in {item.id for item in problem.public_cases}:
        raise AppError(400, "INVALID_CASE", "請選擇這一題的公開測資。")
    state.rates.check("execute:" + actor.id)
    try:
        analysis = analyse(request.code)
    except AnalysisLimit as error:
        raise AppError(400, "AST_LIMIT", str(error)) from error
    code_hash = sha256(request.code.encode()).hexdigest()
    signature = sha256(f"{mode}:{code_hash}:{traced}".encode()).hexdigest()
    request_id = str(request.request_id)
    key = (session_id, request_id)
    claim = state.store.claim(actor, session_id, request_id, mode, signature, code_hash)
    if claim is None:
        return state.results.get(key)

    try:
        counterexample = None
        if analysis.syntax:
            response = {
                "status": "syntax_error", "public_results": [], "diagnostics": [],
                "syntax_error": asdict(analysis.syntax), "elapsed_ms": None, "trace": None,
                "passed": 0, "total": 0,
            }
        else:
            ran = state.runner.evaluate(problem.id, request.code, mode, traced)
            if mode == "run" and ran.counterexample:
                counterexample = ran.counterexample.model_dump()
            public = {case.id: case for case in problem.public_cases}
            if (
                [item.case_id for item in ran.public_results] != list(public) or ran.trace.case_id != traced
                or not ran.passed <= ran.total or ran.total < len(public)
                or mode == "run" and (
                    ran.total != len(public) or ran.passed != sum(
                        item.status == "passed" for item in ran.public_results
                    )
                )
            ):
                raise state.runner.unavailable()
            actual = [
                {**item.model_dump(), "case": public[item.case_id].model_dump()}
                for item in ran.public_results
            ]
            status = next(
                (item.status for item in ran.public_results if item.status not in {"passed", "failed"}),
                "passed" if ran.passed == ran.total else "failed",
            )
            durations = [item.elapsed_ms for item in ran.public_results if item.elapsed_ms is not None]
            response = {
                "status": status, "public_results": actual, "syntax_error": None,
                "diagnostics": public_diagnostics(analysis, problem, ran.public_results, request.code),
                "elapsed_ms": round(sum(durations), 3) if durations else None,
                "passed": ran.passed, "total": ran.total, "trace": ran.trace.model_dump(),
            }
        response.update({
            "run_id": claim, "mode": mode, "score": None,
            "completed": mode == "submit" and response["status"] == "passed",
        })
        summary = {key: response[key] for key in ("status", "elapsed_ms", "passed", "total", "completed")}
        learning = {
            "normalized": normalized_hash(analysis.tree) if analysis.tree else None,
            "starter": STARTERS[problem.id],
            "cases": {case["case_id"]: case["status"] for case in response["public_results"]},
            "evidence": {
                "counterexample": counterexample,
                "public": [
                    {key: case[key] for key in ("case_id", "status", "actual")}
                    for case in response["public_results"]
                ],
                "risks": [{key: hint[key] for key in ("rule_id", "line")} for hint in response["diagnostics"]],
            },
        }
        summary, factors = state.store.finish(session, claim, analysis.fingerprint, summary, learning)
        response.update(summary, score_factors=factors)
        state.results.add(key, response)
        return response
    except Exception:
        state.store.cancel(claim)
        raise


def public_diagnostics(analysis, problem, public_results, source):
    lines = source.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    diagnostics = []
    for item in candidates(analysis, problem.id, problem.function_name):
        evidence = [
            {"case_id": case.case_id, "status": case.status}
            for case in public_results if (
                case.case_id in item.case_ids and case.status != "passed"
                and (not item.requires_evidence or case.status == "failed")
            )
        ]
        if item.requires_evidence and not evidence:
            continue
        prefix = lines[item.line - 1].encode()[: item.column - 1].decode("utf-8", errors="ignore")
        diagnostics.append({
            "rule_id": item.rule_id, "line": item.line,
            "column": len(prefix.encode("utf-16-le")) // 2 + 1,
            "reason": item.reason, "evidence": evidence,
        })
    return diagnostics
