import ast
from dataclasses import dataclass
from hashlib import sha256

MAX_CODE_BYTES = 16 * 1024
MAX_NODES = 1200
MAX_DEPTH = 65


@dataclass(frozen=True)
class SyntaxIssue:
    line: int | None
    column: int | None
    message: str


@dataclass(frozen=True)
class Candidate:
    rule_id: str
    line: int
    column: int
    reason: str
    case_ids: tuple[str, ...]
    requires_evidence: bool = False


@dataclass(frozen=True)
class Analysis:
    fingerprint: str | None
    tree: ast.Module | None
    syntax: SyntaxIssue | None


class AnalysisLimit(ValueError):
    pass


def analyse(code: str) -> Analysis:
    try:
        size = len(code.encode("utf-8"))
    except UnicodeError as error:
        raise AnalysisLimit("程式碼包含無法處理的字元。") from error
    if size > MAX_CODE_BYTES:
        raise AnalysisLimit("程式碼不得超過 16 KiB。")
    try:
        tree = ast.parse(code, filename="<student>")
    except SyntaxError as error:
        return syntax_issue(error)
    except (MemoryError, RecursionError, OverflowError) as error:
        raise AnalysisLimit("程式碼結構超出分析限制。") from error

    queue = [(tree, 1)]
    count = 0
    while queue:
        node, depth = queue.pop()
        count += 1
        if count > MAX_NODES or depth > MAX_DEPTH:
            raise AnalysisLimit("程式碼結構超出分析限制。")
        queue.extend((child, depth + 1) for child in ast.iter_child_nodes(node))
    # Compile the bounded tree to check Python's scope rules. The resulting code is never invoked here.
    try:
        compile(tree, "<student>", "exec", dont_inherit=True)
    except SyntaxError as error:
        return syntax_issue(error)
    except (MemoryError, RecursionError, OverflowError) as error:
        raise AnalysisLimit("程式碼結構超出分析限制。") from error
    fingerprint = sha256(ast.dump(tree, include_attributes=False).encode()).hexdigest()
    return Analysis(fingerprint, tree, None)


def syntax_issue(error: SyntaxError) -> Analysis:
    messages = {
        "invalid syntax": "這裡的 Python 語法不正確。",
        "unexpected indent": "這裡有多餘的縮排。",
        "expected ':'": "這行缺少冒號。",
        "'return' outside function": "return 必須放在函式內。",
        "'break' outside loop": "break 必須放在迴圈內。",
    }
    return Analysis(None, None, SyntaxIssue(
        error.lineno, error.offset, messages.get(error.msg, "無法解析這段 Python，請檢查括號或縮排。")
    ))


def risk(rule_id, node, reason, cases, requires_evidence=False) -> Candidate:
    return Candidate(rule_id, node.lineno, node.col_offset + 1, reason, cases, requires_evidence)


def candidates(analysis: Analysis, problem_id: str, function_name: str) -> list[Candidate]:
    if analysis.tree is None:
        return []
    function = next(
        (node for node in analysis.tree.body if isinstance(node, ast.FunctionDef) and node.name == function_name),
        None,
    )
    if function is None:
        return []
    rules = {
        "array-boundary": array_rules,
        "binary-search": binary_rules,
        "nested-loops": nested_rules,
        "recursion": recursion_rules,
    }
    found = rules[problem_id](function)
    return sorted(found, key=lambda item: (item.line, item.rule_id))[:12]


def array_rules(function):
    results = []
    for node in ast.walk(function):
        if not isinstance(node, ast.For):
            continue
        call = node.iter
        if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name) or call.func.id != "range":
            continue
        stop = call.args[-1] if call.args else None
        if (
            isinstance(stop, ast.BinOp) and isinstance(stop.op, ast.Sub)
            and isinstance(stop.left, ast.Call) and isinstance(stop.left.func, ast.Name)
            and stop.left.func.id == "len" and isinstance(stop.right, ast.Constant) and stop.right.value == 1
        ):
            results.append(risk(
                "array.exclusive-stop", stop, "迴圈的範圍右端點不包含在內，請推演最後一個索引是否被檢查。",
                ("single", "last"),
            ))
    return results


def binary_rules(function):
    results = []
    for node in ast.walk(function):
        if not isinstance(node, ast.While):
            continue
        condition = node.test
        if (
            isinstance(condition, ast.Compare) and len(condition.ops) == 1
            and isinstance(condition.ops[0], ast.Lt)
            and isinstance(condition.left, ast.Name) and condition.left.id == "left"
            and isinstance(condition.comparators[0], ast.Name) and condition.comparators[0].id == "right"
        ):
            results.append(risk(
                "binary.closed-interval", condition, "條件在左右邊界相等時為假。請對照只剩一個候選元素時的公開結果。",
                ("single", "last"), True,
            ))
        for update in ast.walk(node):
            if (
                isinstance(update, ast.Assign) and isinstance(update.value, ast.Name)
                and update.value.id == "mid" and any(
                    isinstance(target, ast.Name) and target.id in {"left", "right"} for target in update.targets
                )
            ):
                results.append(risk(
                    "binary.boundary-progress", update, "邊界更新有機會保留原有效區間。請檢查每次迴圈是否縮小區間。",
                    ("single", "last"),
                ))
    return results


def assigned_zero(statement) -> set[str]:
    if isinstance(statement, ast.Assign) and isinstance(statement.value, ast.Constant) and statement.value.value == 0:
        return {target.id for target in statement.targets if isinstance(target, ast.Name)}
    return set()


def nested_rules(function):
    outside = set()
    results = []
    for statement in function.body:
        outside.update(assigned_zero(statement))
        if not isinstance(statement, ast.For):
            continue
        resets = set().union(*(assigned_zero(item) for item in statement.body))
        for inner in (item for item in statement.body if isinstance(item, ast.For)):
            for update in ast.walk(inner):
                if isinstance(update, ast.AugAssign) and isinstance(update.target, ast.Name):
                    if update.target.id in outside - resets:
                        results.append(risk(
                            "nested.counter-scope", update, "此計數器在外層迴圈之前初始化。請觀察換列時是否沿用上一列的值。",
                            ("multiple",),
                        ))
    return results


def recursion_rules(function):
    calls = [node for node in ast.walk(function) if (
        isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == function.name
    )]
    base = [
        item for item in function.body
        if isinstance(item, ast.If) and any(isinstance(stmt, ast.Return) for stmt in item.body)
    ]
    covers_zero = any(
        isinstance(item.test, ast.UnaryOp) and isinstance(item.test.op, ast.Not)
        or isinstance(item.test, ast.Compare) and any(
            isinstance(value, ast.Constant) and (
                value.value == 0 or isinstance(op, ast.LtE) and value.value == 1
            )
            for op, value in zip(item.test.ops, item.test.comparators)
        )
        for item in base
    )
    if not calls or covers_zero:
        return []
    return [risk(
        "recursion.zero-base", base[0].test if base else calls[0],
        "請檢查輸入為 0 時是否能直接回傳，以及下一次呼叫會往哪個值移動。",
        ("zero", "negative"),
    )]
