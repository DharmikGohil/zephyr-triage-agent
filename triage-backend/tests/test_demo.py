"""The public demo: open to anyone, so it must cost nothing and stay within limits."""

import pytest
from fastapi.testclient import TestClient

from bootstrap.app import DEMO_RUNS_PER_MINUTE, create_app
from bootstrap.env import Settings
from presentation.api.rate_limiter import RateLimiter


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    path = tmp_path_factory.mktemp("var") / "t.sqlite"
    settings = Settings(
        _env_file=None,
        app_env="production",
        public_demo=True,
        doc_search_mode="keyword",
        checkpoint_path=path,
        anthropic_api_key="must-not-be-used",
    )
    assert settings.infrastructure().anthropic_api_key == ""
    with TestClient(create_app(settings)) as client:
        yield client


def test_the_page_loads_and_allows_no_outside_code(demo):
    page = demo.get("/")
    assert "Zephyr triage agent" in page.text
    assert "default-src 'none'" in page.headers["content-security-policy"]


def test_no_live_issues_and_a_limit_for_everyone(demo):
    assert demo.post("/triages", json={"issue_number": 5}).status_code == 422
    codes = [
        demo.post("/triages", json={"title": "shell crash"}).status_code
        for _ in range(DEMO_RUNS_PER_MINUTE + 1)
    ]
    assert codes == [201] * DEMO_RUNS_PER_MINUTE + [429]


def test_the_limit_frees_up_after_a_minute():
    now = [0.0]
    limiter = RateLimiter(2, lambda: now[0])
    assert [limiter.allow() for _ in range(3)] == [True, True, False]
    now[0] = 60.0
    assert limiter.allow()
