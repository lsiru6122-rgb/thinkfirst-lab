import ast
from copy import deepcopy
from hashlib import sha256

PYTHON_NAMES = {"enumerate", "len", "range", "sum", "min", "max", "list", "int", "bool", "zip", "print"}


class NormalizeNames(ast.NodeTransformer):
    def __init__(self):
        self.names: dict[str, str] = {}

    def name(self, value: str) -> str:
        if value in PYTHON_NAMES:
            return value
        return self.names.setdefault(value, f"name{len(self.names)}")

    def visit_Name(self, node):
        node.id = self.name(node.id)
        return node

    def visit_arg(self, node):
        node.arg = self.name(node.arg)
        return self.generic_visit(node)


def normalized_hash(node: ast.AST) -> str:
    normalized = NormalizeNames().visit(deepcopy(node))
    return sha256(ast.dump(normalized, include_attributes=False).encode()).hexdigest()
