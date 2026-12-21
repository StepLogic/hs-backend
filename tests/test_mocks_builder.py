"""Admin test builder (/mocks)."""


def _bank(client, token, prompt, difficulty="medium", subject="math"):
    r = client.post("/api/v1/questions/", headers={"Authorization": f"Bearer {token}"}, json={
        "subject": subject, "grade_level": 11, "question_type": "multiple-choice",
        "prompt": prompt, "options": ["A. 1", "B. 2"], "correct_answer": "A",
        "skill": "linear equations", "explanation": "e", "difficulty": difficulty,
    })
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _hdr(token):
    return {"Authorization": f"Bearer {token}"}


def test_adding_a_bank_question_copies_it_into_the_module(client, admin_token):
    h = _hdr(admin_token)
    a = _bank(client, admin_token, "Solve 2x = 4", "hard")
    b = _bank(client, admin_token, "Solve 3x = 9")
    r1 = client.post("/api/v1/mocks/bloom-mock-1/questions", headers=h,
                     json={"question_id": a, "module": "math1"})
    r2 = client.post("/api/v1/mocks/bloom-mock-1/questions", headers=h,
                     json={"question_id": b, "module": "math1"})
    assert r1.status_code == 201, r1.text
    copy_a, copy_b = r1.json(), r2.json()
    assert copy_a["id"] != a and copy_a["difficulty"] == "hard"
    assert (copy_a["mock_position"], copy_b["mock_position"]) == (0, 1)

    # The bank original is untouched and still searchable; the copy is not in the bank.
    orig = client.get(f"/api/v1/questions/{a}").json()
    assert orig["source_test_id"] is None and orig["mock_module"] is None
    bank = client.get("/api/v1/mocks/bank", headers=h, params={"q": "Solve 2x"}).json()
    assert [x["id"] for x in bank] == [a]

    detail = client.get("/api/v1/mocks/bloom-mock-1", headers=h).json()
    assert [x["prompt"] for x in detail["modules"]["math1"]] == ["Solve 2x = 4", "Solve 3x = 9"]
    listed = client.get("/api/v1/mocks/", headers=h).json()
    assert {"source_test_id": "bloom-mock-1", "modules": {"math1": 2}, "total": 2,
            "has_modules": True} in listed

    # It plays: the student site reads the mock through /questions in module order.
    played = client.get("/api/v1/questions/", params={"source_test_id": "bloom-mock-1"}).json()
    assert [x["mock_module"] for x in played] == ["math1", "math1"]


def test_reorder_and_move_between_modules(client, admin_token):
    h = _hdr(admin_token)
    ids = [client.post("/api/v1/mocks/t-2/questions", headers=h, json={
        "question_id": _bank(client, admin_token, f"q{i}"), "module": "math1"}).json()["id"]
        for i in range(3)]
    # Leaving one out of its module is refused.
    r = client.put("/api/v1/mocks/t-2/modules/math1", headers=h, json={"question_ids": ids[:2]})
    assert r.status_code == 400
    # Move the last one into the hard Module 2, then reverse what is left.
    r = client.put("/api/v1/mocks/t-2/modules/math2_hard", headers=h,
                   json={"question_ids": [ids[2]]})
    assert r.status_code == 200, r.text
    r = client.put("/api/v1/mocks/t-2/modules/math1", headers=h,
                   json={"question_ids": [ids[1], ids[0]]})
    mods = r.json()["modules"]
    assert [x["id"] for x in mods["math1"]] == [ids[1], ids[0]]
    assert [x["id"] for x in mods["math2_hard"]] == [ids[2]]


def test_remove_closes_the_gap_and_keeps_answered_questions(client, admin_token):
    h = _hdr(admin_token)
    ids = [client.post("/api/v1/mocks/t-3/questions", headers=h, json={
        "question_id": _bank(client, admin_token, f"r{i}"), "module": "rw1"}).json()["id"]
        for i in range(3)]
    assert client.delete(f"/api/v1/mocks/t-3/questions/{ids[0]}", headers=h).status_code == 200
    rw1 = client.get("/api/v1/mocks/t-3", headers=h).json()["modules"]["rw1"]
    assert [(x["id"], x["mock_position"]) for x in rw1] == [(ids[1], 0), (ids[2], 1)]

    reg = client.post("/api/v1/auth/register", json={
        "email": "builder@example.com", "password": "secret123", "role": "student"})
    sh = _hdr(reg.json()["access_token"])
    sid = client.get("/api/v1/students/", headers=sh).json()[0]["id"]
    client.post("/api/v1/practice/submit", headers=sh, json={
        "student_id": sid, "subject": "math", "source": "mock",
        "answers": [{"question_id": ids[1], "answer": "A. 1", "is_correct": True,
                     "time_spent": 3}]})
    assert client.delete(f"/api/v1/mocks/t-3/questions/{ids[1]}", headers=h).status_code == 409


def test_builder_is_staff_only_and_checks_its_input(client, admin_token):
    h = _hdr(admin_token)
    assert client.get("/api/v1/mocks/").status_code == 401
    q = _bank(client, admin_token, "x")
    assert client.post("/api/v1/mocks/Bad Id/questions", headers=h,
                       json={"question_id": q, "module": "math1"}).status_code == 400
    assert client.post("/api/v1/mocks/t-4/questions", headers=h,
                       json={"question_id": q, "module": "math3"}).status_code == 400
    copy = client.post("/api/v1/mocks/t-4/questions", headers=h,
                       json={"question_id": q, "module": "math1"}).json()["id"]
    # A copy in one test can't be pulled into another.
    assert client.post("/api/v1/mocks/t-5/questions", headers=h,
                       json={"question_id": copy, "module": "math1"}).status_code == 400
