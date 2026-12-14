"""Extract guarded decisions from the test report without storing fixture prompts."""

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

report = ET.parse(sys.argv[1])
decisions = []
for case in report.iter("testcase"):
    properties = {item.get("name"): item.get("value") for item in case.findall("properties/property")}
    if "guard_expected" not in properties:
        continue
    decisions.append({
        "fixture": case.get("name"),
        "expected": properties["guard_expected"],
        "actual": properties["guard_actual"],
        "reason": properties["guard_reason"],
        "test_passed": all(case.find(tag) is None for tag in ("failure", "error", "skipped")),
    })

negative = [row for row in decisions if row["expected"] == "blocked"]
positive = [row for row in decisions if row["expected"] == "accepted"]
result = {
    "negative_fixtures": len(negative),
    "positive_fixtures": len(positive),
    "negatives_accepted": sum(row["actual"] == "accepted" for row in negative),
    "positives_blocked": sum(row["actual"] == "blocked" for row in positive),
    "decisions": decisions,
}
Path(sys.argv[2]).write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps({name: value for name, value in result.items() if name != "decisions"}))
assert len(negative) >= 50 and positive and all(row["test_passed"] for row in decisions)
