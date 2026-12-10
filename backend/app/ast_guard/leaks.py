import ast
import re
import unicodedata

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.ast_guard.normalization import normalized_hash
from app.catalog import catalog
from app.config import PROJECT

SUBTREES = (ast.Compare, ast.If, ast.Return, ast.For, ast.While, ast.Assign, ast.AugAssign)
CODE_MARKUP = re.compile(r"```(?:python|py)?\s*(.*?)```|`([^`\n]+)`|~~~(?:python|py)?\s*(.*?)~~~", re.I | re.S)
CODE_LINE = re.compile(r"^\s*(?:def |for |while |if |return\b|[a-z_]\w*\s*(?:=|\+=)).*$", re.I | re.M)
COMPARISON = re.compile(r"\b(?:[a-z_]\w*|-?\d+)\s*(?:<=|>=|==|!=|<|>)\s*(?:[a-z_]\w*|-?\d+)\b", re.I)
DIRECT_FIX = re.compile(r"改成|替換|貼上|取代|標準答案|完整解答|正確寫法|直接使用|應該.{0,10}歸零|改用|replace|paste", re.I)


class Wording(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=180)
    explanation: str = Field(min_length=1, max_length=360)
    prediction_prompt: str = Field(min_length=1, max_length=120)


def subtrees(tree: ast.AST) -> set[str]:
    return {normalized_hash(node) for node in ast.walk(tree) if isinstance(node, SUBTREES)}


def repair_signatures(problem_id: str) -> set[str]:
    source = (PROJECT / "problems" / "private" / "solutions" / f"{problem_id}.py").read_text(encoding="utf-8")
    return subtrees(ast.parse(source)) - subtrees(ast.parse(catalog[problem_id].starter_code))


REPAIRS = {problem_id: repair_signatures(problem_id) for problem_id in catalog}


def canonical(value: str) -> str:
    return "".join(char for char in unicodedata.normalize("NFKC", value) if unicodedata.category(char) != "Cf")


def scan(text: str, signatures: set[str]) -> str | None:
    bits = [next(group for group in match.groups() if group is not None) for match in CODE_MARKUP.finditer(text)]
    bits.extend(match.group() for regex in (CODE_LINE, COMPARISON) for match in regex.finditer(text))
    for bit in bits:
        snippet = bit.strip()
        if snippet.endswith(":"):
            snippet += "\n    pass"
        try:
            if subtrees(ast.parse(snippet)) & signatures:
                return "repair_subtree"
        except (SyntaxError, ValueError, RecursionError):
            continue
    if bits or "```" in text or "~~~" in text:
        return "code_fragment"
    if DIRECT_FIX.search(text):
        return "direct_fix"
    return None


def guard(problem_id: str, raw: object, questions: list[str], steps: list[str], prompt: str, prior: list[str]):
    try:
        wording = Wording.model_validate(raw)
    except ValidationError:
        return None, "invalid_format"
    content = [canonical(value) for value in wording.model_dump().values()]
    signatures = REPAIRS[problem_id]
    reason = scan("\n".join(content), signatures)
    if reason:
        return None, reason
    earlier = [canonical(value) for value in prior]
    if earlier and (
        scan(" ".join([*earlier, *content]), signatures)
        or any(scan(f"{previous} {part}", signatures) for previous in earlier for part in content)
    ):
        return None, "cumulative_risk"

    # Provider wording may select the reviewed question and an ordered subset of reviewed steps.
    # Canonical server strings are returned, so control characters and novel paraphrases never pass through.
    allowed_questions = {canonical(question): question for question in questions}
    allowed_steps = {canonical(step): (index, step) for index, step in enumerate(steps)}
    parts = content[1].splitlines()
    if content[0] not in allowed_questions or not parts or any(part not in allowed_steps for part in parts):
        return None, "unreviewed_wording"
    indexes = [allowed_steps[part][0] for part in parts]
    if indexes != sorted(set(indexes)) or content[2] != canonical(prompt):
        return None, "unreviewed_wording"
    return Wording(
        question=allowed_questions[content[0]],
        explanation="\n".join(allowed_steps[part][1] for part in parts),
        prediction_prompt=prompt,
    ), "accepted"
