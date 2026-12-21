"""Admin test builder for full mocks.

A mock is the set of questions sharing a source_test_id, each placed in one of
models.MOCK_MODULES at a mock_position. Adding a bank question copies it into the test,
so the bank original, its lesson links and its answer history stay where they are.
"""
import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app import models
from app.api.deps import get_db, require_roles

router = APIRouter()
staff = require_roles("admin", "teacher")

TEST_ID = re.compile(r"^[a-z0-9][a-z0-9-]{1,63}$")
# Copied when a bank question is added to a test. Placement (lesson/unit/course) is not:
# the copy belongs to the test.
COPIED = (
    "subject", "grade_level", "question_type", "prompt", "context", "options", "pairs",
    "items", "correct_answer", "skill", "explanation", "hint", "wrong_feedback",
    "review_status", "difficulty", "image_url", "image_alt", "figure_table",
)


def _test_id(test_id: str) -> str:
    if not TEST_ID.match(test_id):
        raise HTTPException(400, "Test ids use lowercase letters, digits and dashes, e.g. bloom-mock-1")
    return test_id


def _module(module: str) -> str:
    if module not in models.MOCK_MODULES:
        raise HTTPException(400, f"Module must be one of {', '.join(models.MOCK_MODULES)}")
    return module


def _value(x):
    return x.value if hasattr(x, "value") else x


def _summary(q: models.Question) -> dict:
    return {
        "id": q.id,
        "prompt": q.prompt,
        "subject": _value(q.subject),
        "skill": q.skill,
        "difficulty": _value(q.difficulty),
        "question_type": _value(q.question_type),
        "review_status": _value(q.review_status),
        "mock_module": q.mock_module,
        "mock_position": q.mock_position,
    }


def _questions(db: Session, test_id: str) -> list[models.Question]:
    return (db.query(models.Question)
            .filter(models.Question.source_test_id == test_id)
            .order_by(models.Question.mock_module, models.Question.mock_position,
                      models.Question.id)
            .all())


@router.get("/")
def list_mocks(db: Session = Depends(get_db), _staff=Depends(staff)) -> list[dict]:
    """Every test with module data or a fullmock-style id, with questions per module."""
    rows = (db.query(models.Question.source_test_id, models.Question.mock_module,
                     func.count(models.Question.id))
            .filter(models.Question.source_test_id.isnot(None))
            .group_by(models.Question.source_test_id, models.Question.mock_module)
            .all())
    tests: dict[str, dict] = {}
    for test_id, module, n in rows:
        t = tests.setdefault(test_id, {"source_test_id": test_id, "modules": {}, "total": 0,
                                       "has_modules": False})
        t["modules"][module or "unassigned"] = n
        t["total"] += n
        t["has_modules"] = t["has_modules"] or bool(module)
    return sorted(
        (t for t in tests.values() if t["has_modules"] or "mock" in t["source_test_id"]),
        key=lambda t: t["source_test_id"],
    )


@router.get("/bank")
def search_bank(
    db: Session = Depends(get_db),
    _staff=Depends(staff),
    q: Optional[str] = None,
    subject: Optional[str] = None,
    skill: Optional[str] = None,
    difficulty: Optional[models.Difficulty] = None,
    limit: int = Query(30, ge=1, le=100),
) -> list[dict]:
    """Published bank questions to add to a test. Questions already in a test are left
    out: they are copies, and adding a copy of a copy would only clutter the search."""
    query = db.query(models.Question).filter(
        models.Question.source_test_id.is_(None),
        models.Question.review_status == models.ReviewStatus.PUBLISHED,
    )
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(or_(models.Question.prompt.ilike(like),
                                 models.Question.skill.ilike(like)))
    if subject:
        query = query.filter(models.Question.subject == subject)
    if skill:
        query = query.filter(models.Question.skill == skill)
    if difficulty:
        query = query.filter(models.Question.difficulty == difficulty)
    return [_summary(x) for x in query.order_by(models.Question.id).limit(limit).all()]


@router.get("/{test_id}")
def read_mock(test_id: str, db: Session = Depends(get_db), _staff=Depends(staff)) -> dict:
    _test_id(test_id)
    modules: dict[str, list[dict]] = {m: [] for m in models.MOCK_MODULES}
    unassigned = []
    for q in _questions(db, test_id):
        (modules[q.mock_module] if q.mock_module in modules else unassigned).append(_summary(q))
    return {"source_test_id": test_id, "modules": modules, "unassigned": unassigned}


class AddQuestion(BaseModel):
    question_id: str
    module: str


@router.post("/{test_id}/questions", status_code=201)
def add_question(test_id: str, body: AddQuestion, db: Session = Depends(get_db),
                 _staff=Depends(staff)) -> dict:
    """Copy a bank question to the end of a module. A question already in this test is
    moved there instead."""
    _test_id(test_id)
    module = _module(body.module)
    src = db.get(models.Question, body.question_id)
    if src is None:
        raise HTTPException(404, "Question not found")
    if src.source_test_id and src.source_test_id != test_id:
        raise HTTPException(400, "That question belongs to another test; add the bank original")
    last = (db.query(func.max(models.Question.mock_position))
            .filter(models.Question.source_test_id == test_id,
                    models.Question.mock_module == module).scalar())
    position = 0 if last is None else last + 1
    if src.source_test_id == test_id:
        q = src
    else:
        q = models.Question(**{k: getattr(src, k) for k in COPIED})
        q.source_test_id = test_id
        db.add(q)
    q.mock_module, q.mock_position = module, position
    db.commit()
    db.refresh(q)
    return _summary(q)


class ModuleOrder(BaseModel):
    question_ids: list[str] = Field(..., max_length=200)


@router.put("/{test_id}/modules/{module}")
def set_module(test_id: str, module: str, body: ModuleOrder, db: Session = Depends(get_db),
               _staff=Depends(staff)) -> dict:
    """The listed questions become this module, in this order. Each must already be in
    the test; one from another module moves here. Every question now in the module must
    be listed, so nothing drops out by accident."""
    _test_id(test_id)
    _module(module)
    ids = body.question_ids
    if len(set(ids)) != len(ids):
        raise HTTPException(400, "A question is listed twice")
    found = {q.id: q for q in db.query(models.Question).filter(
        models.Question.source_test_id == test_id, models.Question.id.in_(ids)).all()}
    missing = [i for i in ids if i not in found]
    if missing:
        raise HTTPException(400, f"Not in this test: {', '.join(missing)}")
    current = {i for (i,) in db.query(models.Question.id).filter(
        models.Question.source_test_id == test_id, models.Question.mock_module == module)}
    left_out = current - set(ids)
    if left_out:
        raise HTTPException(400, "List every question in the module; remove one with DELETE")
    for pos, i in enumerate(ids):
        found[i].mock_module, found[i].mock_position = module, pos
    db.commit()
    return read_mock(test_id, db)


@router.delete("/{test_id}/questions/{question_id}")
def remove_question(test_id: str, question_id: str, db: Session = Depends(get_db),
                    _staff=Depends(staff)) -> dict:
    """Delete a question from a test. Refused once a student has answered it, so past
    results keep the question they were scored on."""
    _test_id(test_id)
    q = db.get(models.Question, question_id)
    if q is None or q.source_test_id != test_id:
        raise HTTPException(404, "Question not in this test")
    answered = db.query(models.UserAnswer.id).filter(
        models.UserAnswer.question_id == question_id).first()
    if answered:
        raise HTTPException(409, "Students have answered this question, so it stays")
    module = q.mock_module
    db.delete(q)
    db.flush()
    if module:
        rest = (db.query(models.Question)
                .filter(models.Question.source_test_id == test_id,
                        models.Question.mock_module == module)
                .order_by(models.Question.mock_position).all())
        for pos, x in enumerate(rest):
            x.mock_position = pos
    db.commit()
    return {"ok": True}
