from app.matcher import score_job
def test_relevant_junior_role():
    score,reasons=score_job({"title":"Junior Python Backend Developer","description":"Python FastAPI PostgreSQL entry level","location":"Bengaluru","remote":False})
    assert score>=70
    assert reasons


def test_senior_role_is_penalized():
    score,reasons=score_job({"title":"Senior Principal Python Engineer","description":"10+ years experience staff engineer","location":"Delhi","remote":False})
    assert score<=40
    assert any("senior" in reason.lower() for reason in reasons)


def test_remote_role_receives_location_points():
    score,reasons=score_job({"title":"AI Engineer","description":"Build RAG systems in Python","location":"Remote","remote":True})
    assert score>=60
    assert any("remote" in reason.lower() for reason in reasons)
