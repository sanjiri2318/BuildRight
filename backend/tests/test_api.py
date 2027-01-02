import pytest

PLOT = {"width": 40, "depth": 60, "road_width": 30, "road_sides": ["N"], "unit": "ft"}
API = "/api/v1"


@pytest.fixture
def pid(user):
    r = user.post(f"{API}/projects", json={"name": "Guduvanchery house", "plot": PLOT})
    assert r.status_code == 201
    return r.json()["project_id"]


def chat(c, pid, text, **kw):
    r = c.post(f"{API}/projects/{pid}/chat", json={"text": text, **kw})
    assert r.status_code == 200, r.text
    return r.json()


def test_login_rules(client):
    who = {"email": "B@Example.com", "password": "long enough"}
    assert client.get(f"{API}/projects").status_code == 401
    assert client.post(f"{API}/auth/signup", json={**who, "password": "short"}).status_code == 422
    assert client.post(f"{API}/auth/signup", json=who).status_code == 201
    assert client.post(f"{API}/auth/signup", json=who).status_code == 409
    assert client.post(f"{API}/auth/login", json={**who, "password": "wrong one"}).status_code == 401
    assert client.post(f"{API}/auth/login", json={**who, "email": "none@example.com"}).status_code == 401
    assert client.post(f"{API}/auth/login", json={**who, "email": "b@example.com"}).status_code == 200


def test_new_project_shows_limits_first(user, pid):
    r = user.get(f"{API}/projects/{pid}").json()
    assert r["plan"]["rooms"] == [] and r["zone"]["w"] > 0
    assert r["limits"]["front_setback_m"] == 3.0 and r["limits"]["max_floors"] == 3
    assert {c["status"] for c in r["checks"] if c["rule_id"] != "TN-COVERAGE"} <= {"PASS", "UNKNOWN"}


def test_chat_edit_undo_redo(user, pid):
    a = chat(user, pid, "2BHK with one car parking")
    assert a["needs_answer"] and a["plan"]["version"] == 1
    b = chat(user, pid, "one bathroom attached to bedroom 1")
    assert b["plan"]["version"] == 2 and any(r["attached_to"] == "bedroom_1" for r in b["plan"]["rooms"])
    c = chat(user, pid, "make it bigger", selected="kitchen_1")
    old, new = (next(r for r in x["plan"]["rooms"] if r["id"] == "kitchen_1") for x in (b, c))
    assert new["w"] == pytest.approx(old["w"] + 0.305, abs=1e-3)
    u = user.post(f"{API}/projects/{pid}/undo").json()
    assert u["plan"] == b["plan"] and u["can_redo"] and u["history"][-1]["undone"]
    assert user.post(f"{API}/projects/{pid}/redo").json()["plan"] == c["plan"]
    d = chat(user, pid, "undo")
    assert d["plan"]["version"] == 2
    e = chat(user, pid, "add a pooja room")          # a new change replaces what was undone
    assert e["plan"]["version"] == 3 and not e["can_redo"] and len(e["history"]) == 3
    assert len(user.get(f"{API}/projects/{pid}").json()["messages"]) == 10


def test_reopened_plan_keeps_doors_windows_and_pillars(user, pid):
    a = chat(user, pid, "1BHK with one bathroom")
    b = user.get(f"{API}/projects/{pid}").json()
    assert a["plan"] == b["plan"] and b["plan"]["doors"] and b["plan"]["windows"] and b["plan"]["columns"]


def test_what_does_not_fit_is_explained(user, pid):
    chat(user, pid, "1BHK with one bathroom")
    before = user.get(f"{API}/projects/{pid}").json()["plan"]
    r = chat(user, pid, "make the hall 90 x 90")
    assert "could not" in r["reply"] and r["plan"] == before
    r = user.post(f"{API}/projects/{pid}/operations", json={"operations": [{"op": "remove_room", "params": {"target": "hall_9"}}]})
    assert r.status_code == 422 and r.json()["error"] == "op_invalid"


def test_tamil_reply(user, pid):
    r = chat(user, pid, "2BHK வீடு வேண்டும், ஒரு குளியலறை", lang="ta")
    assert "படுக்கையறை" in r["reply"] and len(r["plan"]["rooms"]) >= 5
    assert "இடம் போதாது" in chat(user, pid, "ஹாலை 90 x 90 அடி ஆக்கு", lang="ta")["reply"]


def test_other_people_cannot_see_a_project(user, pid):
    other = user.post(f"{API}/auth/signup", json={"email": "c@example.com", "password": "long enough"}).json()["token"]
    head = {"Authorization": f"Bearer {other}"}
    for method, path in (("get", ""), ("delete", ""), ("post", "/undo"), ("get", "/export?format=png"), ("get", "/checks"), ("post", "/duplicate")):
        assert getattr(user, method)(f"{API}/projects/{pid}{path}", headers=head).status_code == 404
    assert user.get(f"{API}/projects", headers=head).json() == []


def test_rename_duplicate_delete(user, pid):
    chat(user, pid, "1BHK with one bathroom")
    assert user.patch(f"{API}/projects/{pid}", json={"name": "Amma's house"}).json()["name"] == "Amma's house"
    copy = user.post(f"{API}/projects/{pid}/duplicate").json()["id"]
    chat(user, copy, "add a pooja room")
    assert len(user.get(f"{API}/projects/{pid}").json()["history"]) == 1
    assert user.delete(f"{API}/projects/{pid}").status_code == 204
    assert [p["id"] for p in user.get(f"{API}/projects").json()] == [copy]
    from sqlalchemy import func, select
    from app.models.db import OperationRow, PlanRow, Project, SessionLocal
    with SessionLocal() as db:                       # nothing is left behind
        assert db.scalar(select(func.count()).select_from(PlanRow).where(PlanRow.project_id == pid)) == 0
        assert db.scalar(select(func.count()).select_from(OperationRow).where(~OperationRow.plan_id.in_(select(PlanRow.id)))) == 0
        assert db.scalar(select(func.count()).select_from(Project)) == 1


def test_rules_page_lists_every_source(client):
    for lang in ("en", "ta"):
        rules = client.get(f"{API}/rules/tn_2019?lang={lang}").json()
        assert len(rules) == 13 and all(r["source"] for r in rules if r["rule_id"] != "BR-ACCESS")


def test_static_files_stay_inside_the_folder(client):
    assert "secret" not in client.get("/..%2f..%2fconfig.py").text


def test_the_list_counts_the_same_problems_as_the_project(user):
    """Also for a house saved before houses had a terrace."""
    from sqlalchemy import select
    from app.models.db import PlanRow, SessionLocal
    plot = {"width": 30, "depth": 40, "road_width": 30, "road_sides": ["S"], "unit": "ft"}
    pid = user.post("/api/v1/projects", json={"name": "Old", "plot": plot}).json()["project_id"]
    user.post(f"/api/v1/projects/{pid}/chat", json={"text": "2BHK with car parking, attached bathroom, pooja"})
    with SessionLocal() as db:
        r = db.scalars(select(PlanRow).where(PlanRow.project_id == pid).order_by(PlanRow.version.desc())).first()
        r.structure_json = {k: v for k, v in r.structure_json.items() if k in ("walls", "columns")}
        r.checks_json = []
        db.commit()
    inside = [c for c in user.get(f"/api/v1/projects/{pid}").json()["checks"] if c["status"] in ("FAIL", "WARN")]
    assert inside and user.get("/api/v1/projects").json()[0]["problems"] == len(inside)


def test_password_guessing_is_slowed_down(user):
    who = {"email": "a@example.com", "password": "wrong one"}
    assert [user.post(f"{API}/auth/login", json=who).status_code for _ in range(11)] == [401] * 10 + [429]
    assert user.post(f"{API}/auth/login", json={**who, "email": "other@example.com"}).status_code == 401


def test_deleting_an_account_removes_its_houses(user, pid):
    from app.models.db import Message, PlanRow, Project, SessionLocal
    chat(user, pid, "1BHK")
    assert user.post(f"{API}/auth/delete-account", json={"password": "wrong one"}).status_code == 403
    assert user.post(f"{API}/auth/delete-account", json={"password": "long enough"}).status_code == 204
    assert user.get(f"{API}/projects").status_code == 401
    with SessionLocal() as db:
        assert not any(db.query(t).count() for t in (Project, PlanRow, Message))


def test_an_account_has_a_limit_of_houses(user, pid, monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings(), "max_projects", 2)
    assert user.post(f"{API}/projects/{pid}/duplicate").status_code == 201
    assert user.post(f"{API}/projects/{pid}/duplicate").status_code == 409
    assert user.post(f"{API}/projects", json={"name": "One more", "plot": PLOT}).status_code == 409


def test_a_hosted_database_address_works(monkeypatch):
    from app.config import settings
    monkeypatch.setenv("BUILDRIGHT_DB", "postgres://u:p@host/db")
    assert settings.__wrapped__().db == "postgresql+psycopg2://u:p@host/db"


def test_a_website_needs_only_the_database_address(monkeypatch):
    from app.config import settings
    for name in ("BUILDRIGHT_DB", "BUILDRIGHT_SECRET"):
        monkeypatch.delenv(name)
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@host/db?sslmode=require")
    s = settings.__wrapped__()
    assert s.db == "postgresql+psycopg2://u:p@host/db?sslmode=require" and len(s.secret) == 64


def test_every_file_of_the_web_app_fits_a_website_host(client):
    """Vercel sends at most 4.5 MB in one answer."""
    from app.main import STATIC
    for f in (x for x in STATIC.rglob("*") if x.is_file()):
        r = client.get("/" + f.relative_to(STATIC).as_posix())
        assert r.status_code == 200 and len(r.content) == f.stat().st_size < 4_400_000
        assert ("immutable" in r.headers["cache-control"]) == ("assets" in f.parts)


def test_a_returning_visitor_gets_the_new_version(client):
    """The page is never kept, and every answer names the newest version, so a page from before an update loads again."""
    for path in ("/", "/index.html", "/projects"):
        r = client.get(path)
        assert r.headers["cache-control"] == "no-store" and "etag" not in r.headers
    assert client.get("/api/v1/health").headers["x-app-version"] in client.get("/").text
