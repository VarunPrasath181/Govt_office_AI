import operator
from dataclasses import dataclass, field

from backend.schemes import DOCS

OPS = {
    ">=": operator.ge, "<=": operator.le, ">": operator.gt, "<": operator.lt,
    "==": operator.eq, "!=": operator.ne,
    "between": lambda a, b: b[0] <= a <= b[1],
    "in": lambda a, b: a in b,
}


@dataclass
class Decision:
    status: str                                   # APPROVED / REJECTED / NEEDS_INFO
    reasons: list = field(default_factory=list)
    checks: list = field(default_factory=list)    # [(rule message, passed?)]


def evaluate(scheme: dict, data: dict, uploaded_docs: list) -> Decision:
    # 1. All required documents present?
    missing = [d for d in scheme["docs"] if d not in uploaded_docs]
    if missing:
        return Decision("NEEDS_INFO", [f"Missing document: {DOCS[d]['label']}" for d in missing])

    # 2. Run every eligibility rule
    checks = [(r["msg"], OPS[r["op"]](data[r["field"]], r["value"])) for r in scheme["rules"]]
    failed = [msg for msg, ok in checks if not ok]
    if failed:
        return Decision("REJECTED", failed, checks)
    return Decision("APPROVED", ["All eligibility rules satisfied"], checks)