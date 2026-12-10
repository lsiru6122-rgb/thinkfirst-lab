"""Construct small public probes from a witnessed failure. No caller supplies probe inputs."""

from hashlib import sha256


def boundary_probes(problem, case, code, excluded):
    args = case["args"]
    problem_id = problem["id"]
    seed = int.from_bytes(sha256(code.encode()).digest()[:2], "big")
    for index in range(6):
        offset = 11 + (seed + 19 * index) % 79
        if problem_id == "recursion":
            probe = [-offset]
            expected = -1
        elif problem_id == "nested-loops":
            rows, threshold = args
            probe = [[[value + offset for value in row] for row in rows], threshold + offset]
            expected = case["expected"]
        else:
            values, target = args
            probe = [[value + offset for value in values], target + offset]
            expected = case["expected"]
        if probe not in excluded:
            yield probe, expected
