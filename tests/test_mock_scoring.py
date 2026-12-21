"""Estimated SAT scores for full mocks (app.mock_scoring)."""
from app.mock_scoring import EASY_ROUTE_CAP, section_score


def _items(module, n, right, difficulty="medium"):
    return [(module, difficulty, i < right) for i in range(n)]


def test_all_right_on_the_harder_route_is_800():
    s = section_score(_items("math1", 22, 22) + _items("math2_hard", 22, 22))
    assert (s["score"], s["high"], s["route"]) == (800, 800, "hard")


def test_easier_route_is_capped():
    s = section_score(_items("math1", 22, 22) + _items("math2_easy", 22, 22))
    assert s["score"] == EASY_ROUTE_CAP and s["high"] == EASY_ROUTE_CAP
    assert s["route"] == "easy"


def test_nothing_right_is_200():
    s = section_score(_items("rw1", 27, 0) + _items("rw2_easy", 27, 0))
    assert (s["score"], s["low"]) == (200, 200)


def test_hard_questions_count_for_more():
    hard_right = [("math1", "hard", True), ("math1", "easy", False)]
    easy_right = [("math1", "hard", False), ("math1", "easy", True)]
    assert section_score(hard_right)["score"] > section_score(easy_right)["score"]


def test_scores_land_on_tens_with_a_range_around_them():
    s = section_score(_items("math1", 22, 13) + _items("math2_hard", 22, 9))
    assert s["score"] % 10 == 0
    assert s["low"] == s["score"] - 30 and s["high"] == s["score"] + 30
    assert (s["correct"], s["total"]) == (22, 44)


def _seed(source="fullmock-7"):
    from app import models
    from tests.conftest import TestingSessionLocal

    db = TestingSessionLocal()
    ids = {}
    for module in ("rw1", "rw2_hard", "rw2_easy", "math1", "math2_hard", "math2_easy"):
        for pos in range(2):
            q = models.Question(
                subject="math" if module.startswith("math") else "english_language_arts",
                grade_level=11, question_type="multiple-choice", prompt=f"{module}-{pos}",
                options=["A. 1", "B. 2"], correct_answer="A", skill="s", explanation="e",
                source_test_id=source, mock_module=module, mock_position=pos,
            )
            db.add(q); db.flush()
            ids[(module, pos)] = q.id
    db.commit(); db.close()
    return ids


def _student(client):
    reg = client.post("/api/v1/auth/register", json={
        "email": "mock@example.com", "password": "secret123", "role": "student"})
    hdr = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    return hdr, client.get("/api/v1/students/", headers=hdr).json()[0]["id"]


def test_mock_score_endpoint_counts_skipped_questions_as_wrong(client):
    ids = _seed()
    hdr, _ = _student(client)
    # Both sections, routed hard in R&W and easy in Math; one math1 question never sent.
    answers = [
        {"question_id": ids[("rw1", 0)], "answer": "A. 1"},
        {"question_id": ids[("rw1", 1)], "answer": "A. 1"},
        {"question_id": ids[("rw2_hard", 0)], "answer": "A. 1"},
        {"question_id": ids[("rw2_hard", 1)], "answer": "A. 1"},
        {"question_id": ids[("math1", 0)], "answer": "B. 2"},
        {"question_id": ids[("math2_easy", 0)], "answer": "A. 1"},
        {"question_id": ids[("math2_easy", 1)], "answer": "A. 1"},
    ]
    r = client.post("/api/v1/practice/mock-score", headers=hdr, json={"answers": answers})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["source_test_id"] == "fullmock-7"
    rw, math = body["sections"]["rw"], body["sections"]["math"]
    assert (rw["score"], rw["route"]) == (800, "hard")
    assert (math["route"], math["correct"], math["total"]) == ("easy", 2, 4)
    assert math["high"] <= EASY_ROUTE_CAP
    assert body["total"]["score"] == rw["score"] + math["score"]


def test_mock_score_needs_sign_in(client):
    ids = _seed()
    r = client.post("/api/v1/practice/mock-score",
                    json={"answers": [{"question_id": ids[("rw1", 0)], "answer": "A"}]})
    assert r.status_code == 401


def test_submitting_a_mock_saves_its_score(client):
    ids = _seed()
    hdr, student_id = _student(client)
    answers = [{"question_id": ids[("math1", p)], "answer": "A. 1", "is_correct": False,
                "time_spent": 5} for p in range(2)]
    answers += [{"question_id": ids[("math2_hard", p)], "answer": "A. 1", "is_correct": False,
                 "time_spent": 5} for p in range(2)]
    r = client.post("/api/v1/practice/submit", headers=hdr, json={
        "student_id": student_id, "subject": "math", "source": "mock", "answers": answers})
    assert r.status_code == 200, r.text
    scaled = r.json()["test_result"]["scaled_score"]
    assert scaled["sections"]["math"]["score"] == 800
    assert scaled["total"] is None


def test_ordinary_practice_saves_no_scaled_score(client):
    ids = _seed()
    hdr, student_id = _student(client)
    r = client.post("/api/v1/practice/submit", headers=hdr, json={
        "student_id": student_id, "subject": "math", "source": "drill",
        "answers": [{"question_id": ids[("math1", 0)], "answer": "A. 1", "is_correct": True,
                     "time_spent": 5}]})
    assert r.status_code == 200
    assert r.json()["test_result"]["scaled_score"] is None
