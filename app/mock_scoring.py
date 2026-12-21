"""Estimated SAT scores for our full mocks.

The real SAT scores with Item Response Theory, calibrated on millions of answers we don't
have. This is the stand-in: a right answer earns points by its difficulty, and the
section's share of the points maps onto 200-800. Which Module 2 the student was routed to
sets the ceiling, as on the SAT: the harder module opens the whole scale, the easier one
caps it. The score is shown as a range because it is an estimate.

Swap this for a model fitted on our own students' answers once each question has a few
hundred of them.
"""
from sqlalchemy.orm import Session

from app import models

WEIGHTS = {"easy": 1.0, "medium": 1.5, "hard": 2.0}
FLOOR, TOP = 200, 800
# The best score a student routed to the easier Module 2 can reach.
EASY_ROUTE_CAP = 600
# Half the width of the range shown around the estimate.
SPREAD = 30


def _value(x) -> str:
    return x.value if hasattr(x, "value") else str(x)


def section_of(q) -> str:
    if q.mock_module:
        return "math" if q.mock_module.startswith("math") else "rw"
    return "math" if _value(q.subject) == "math" else "rw"


def _round10(x: float) -> int:
    return int(round(x / 10.0)) * 10


def section_score(items: list[tuple]) -> dict:
    """items: (mock_module or None, difficulty, is_correct) for every question in the
    modules the student took, answered or not."""
    modules = {m for m, _, _ in items if m}
    route = "hard" if any(m.endswith("_hard") for m in modules) else (
        "easy" if any(m.endswith("_easy") for m in modules) else None)
    possible = sum(WEIGHTS.get(d, 1.5) for _, d, _ in items)
    earned = sum(WEIGHTS.get(d, 1.5) for _, d, ok in items if ok)
    share = earned / possible if possible else 0.0
    top = EASY_ROUTE_CAP if route == "easy" else TOP
    score = _round10(FLOOR + (top - FLOOR) * share)
    return {
        "score": score,
        "low": max(FLOOR, score - SPREAD),
        "high": min(top, score + SPREAD),
        "route": route,
        "correct": sum(1 for _, _, ok in items if ok),
        "total": len(items),
    }


def score_mock(db: Session, graded: dict[str, bool]) -> dict | None:
    """graded: question id -> is_correct, already checked against the bank.

    Questions the student skipped count as wrong: the denominator is every question in
    the modules they took, read from the bank, not only the ones the client sent."""
    answered = db.query(models.Question).filter(models.Question.id.in_(list(graded))).all()
    tests = {q.source_test_id for q in answered if q.source_test_id}
    if not answered or len(tests) != 1:
        return None
    test_id = tests.pop()
    taken = {q.mock_module for q in answered if q.mock_module}
    if taken:
        pool = (db.query(models.Question)
                .filter(models.Question.source_test_id == test_id,
                        models.Question.mock_module.in_(taken)).all())
    else:
        # A mock without module data plays as one set: score what was sent.
        pool = answered

    by_section: dict[str, list[tuple]] = {}
    for q in pool:
        by_section.setdefault(section_of(q), []).append(
            (q.mock_module, _value(q.difficulty), graded.get(q.id, False)))
    sections = {name: section_score(items) for name, items in by_section.items()}

    total = None
    if {"rw", "math"} <= sections.keys():
        rw, math = sections["rw"], sections["math"]
        total = {k: rw[k] + math[k] for k in ("score", "low", "high")}
    return {"source_test_id": test_id, "sections": sections, "total": total}
