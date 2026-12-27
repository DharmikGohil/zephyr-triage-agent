"""The whole application on the real data: HTTP, workflow, MCP, search and ontology."""

import json

import pytest
from fastapi.testclient import TestClient

from bootstrap.app import create_app
from bootstrap.env import Settings

HEADERS = {"Authorization": "Bearer secret"}
TITLE = "drivers: can: mcan: wrong timing on nucleo_g474re"


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    path = tmp_path_factory.mktemp("var") / "t.sqlite"
    settings = Settings(_env_file=None, checkpoint_path=path, api_token="secret")
    with TestClient(create_app(settings)) as c:
        yield c


def test_triage_and_review(client):
    started = client.post("/triages", json={"title": TITLE}, headers=HEADERS)
    assert started.status_code == 201
    triage = started.json()
    assert triage["areas"][0]["area"] == "area: CAN"
    assert triage["platforms"] == ["platform: STM32"]
    assert triage["evidence"]["unavailable"] == []

    url = f"/triages/{triage['id']}"
    review = {"action": "approve", "reviewer": "Asha"}
    assert client.get(url, headers=HEADERS).json() == triage
    done = client.post(f"{url}/review", json=review, headers=HEADERS)
    assert done.json()["status"] == "approved"
    assert client.post(f"{url}/review", json=review, headers=HEADERS).status_code == 409


def test_a_live_run_reports_each_step_and_then_the_result(client):
    with client.stream("POST", "/triages/live", json={"title": TITLE}, headers=HEADERS) as reply:
        events = [json.loads(line) for line in reply.iter_lines()]
    steps = [e["step"]["step"] for e in events[:-1]]
    assert steps == ["gather", "classify", "check_duplicate", "draft"]
    assert events[1]["step"]["detail"].startswith("CAN, ")
    triage = events[-1]["triage"]
    assert client.get(f"/triages/{triage['id']}", headers=HEADERS).json() == triage


def test_a_token_is_required(client):
    assert client.post("/triages", json={"title": TITLE}).status_code == 401
    assert client.post("/triages/live", json={"title": TITLE}).status_code == 401
    wrong = {"Authorization": "Bearer nope"}
    assert client.get("/triages/x", headers=wrong).status_code == 401
    assert client.get("/health").status_code == 200


@pytest.mark.parametrize("body", [{}, {"title": TITLE, "issue_number": 5}, {"title": "x"}])
def test_bad_requests(client, body):
    assert client.post("/triages", json=body, headers=HEADERS).status_code == 422


def test_unknown_runs_and_empty_edits(client):
    assert client.get("/triages/nope", headers=HEADERS).status_code == 404
    edit = {"action": "edit", "reviewer": "Asha"}
    assert client.post("/triages/nope/review", json=edit, headers=HEADERS).status_code == 409


def test_production_needs_tokens():
    with pytest.raises(ValueError, match="API_TOKEN"):
        Settings(_env_file=None, app_env="production")
