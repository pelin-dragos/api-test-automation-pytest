import json
from pathlib import Path

import httpx
import pytest
import respx

from toolshop_api_tests.client import EXCHANGE_LISTENERS, ApiClient
from toolshop_api_tests.metrics import (
    FAILED,
    PASSED,
    XFAILED,
    Run,
    TestResult,
    load_run,
    parse_junit,
    render_markdown,
    summarize,
)
from toolshop_api_tests.redact import MASK, parse_body, truncate
from toolshop_api_tests.reporting import exchange_attachments, step_title


def exchange() -> httpx.Response:
    """A completed exchange exactly as the report hook receives it (with its timing)."""
    captured: list[httpx.Response] = []
    EXCHANGE_LISTENERS.append(captured.append)
    try:
        with respx.mock:
            respx.post("http://toolshop.test/users/login").mock(
                return_value=httpx.Response(
                    200, json={"access_token": "token-value-123", "expires_in": 300}
                )
            )
            ApiClient("http://toolshop.test").request(
                "POST",
                "/users/login",
                params={"x": 1},
                json={"email": "a@example.test", "password": "pw-value-456"},
                headers={"Authorization": "Bearer secret-token"},
            )
    finally:
        EXCHANGE_LISTENERS.remove(captured.append)
    return captured[0]


def test_the_step_title_shows_the_request_and_the_outcome() -> None:
    title = step_title(exchange())

    assert title.startswith("POST /users/login?x=1 -> 200")


def test_attachments_hide_passwords_tokens_and_authorization_headers() -> None:
    attachments = exchange_attachments(exchange())

    assert [a.name for a in attachments] == ["request", "response"]
    everything = "".join(a.text for a in attachments)
    assert "pw-value-456" not in everything
    assert "token-value-123" not in everything
    assert "secret-token" not in everything
    assert "a@example.test" in everything  # ordinary data stays readable
    assert MASK in everything
    assert all(json.loads(a.text) for a in attachments)


def test_body_helpers_handle_json_text_and_empty_content() -> None:
    assert parse_body(b"") is None
    assert parse_body(b'{"a": 1}') == {"a": 1}
    assert parse_body(b"<html>") == "<html>"
    assert truncate("short") == "short"
    assert truncate("x" * 10, limit=4).startswith("xxxx...")


JUNIT = """<?xml version="1.0" encoding="utf-8"?>
<testsuites><testsuite name="pytest" tests="4" time="12.5">
  <testcase classname="tests.api.catalogue.test_x" name="test_ok" time="1.0"/>
  <testcase classname="tests.api.shop.test_y" name="test_bad" time="3.0">
    <failure message="f"/></testcase>
  <testcase classname="tests.api.shop.test_y" name="test_known" time="2.0">
    <skipped type="pytest.xfail" message="DEF-007"/></testcase>
  <testcase classname="tests.api.test_auth" name="test_top" time="0.5">
    <skipped type="pytest.skip" message="why"/></testcase>
</testsuite></testsuites>
"""


def test_a_junit_file_is_read_into_outcomes_packages_and_time(tmp_path: Path) -> None:
    path = tmp_path / "junit.xml"
    path.write_text(JUNIT, encoding="utf-8")

    results, wall = parse_junit(path)

    assert wall == 12.5
    assert [(r.package, r.outcome) for r in results] == [
        ("catalogue", PASSED),
        ("shop", FAILED),
        ("shop", XFAILED),
        ("(top level)", "skipped"),
    ]


def test_a_run_adds_up_the_phases_in_its_folder(tmp_path: Path) -> None:
    (tmp_path / "junit-parallel.xml").write_text(JUNIT, encoding="utf-8")
    (tmp_path / "junit-serial.xml").write_text(JUNIT, encoding="utf-8")

    run = load_run(tmp_path)

    assert run.wall_seconds == 25.0
    assert len(run.results) == 8


def result(name: str, outcome: str, seconds: float = 1.0) -> TestResult:
    return TestResult(name, "shop", outcome, seconds)


def test_tests_with_different_outcomes_between_runs_are_flagged_as_unstable() -> None:
    first = Run([result("a", PASSED), result("b", PASSED)], 10.0)
    second = Run([result("a", PASSED), result("b", FAILED)], 12.0)

    summary = summarize([first, second])

    assert summary.flaky == ["b"]
    assert summary.flaky_rate == 0.5
    assert summary.wall_seconds == [10.0, 12.0]


def test_identical_runs_have_no_unstable_tests_and_the_report_says_so() -> None:
    runs = [Run([result("a", PASSED, 2.0), result("b", XFAILED, 5.0)], 7.0)] * 2

    summary = summarize(runs)
    report = render_markdown(summary)

    assert summary.flaky == []
    assert "Unstable tests (different outcome between runs): 0" in report
    assert summary.slowest[0].name == "b"
    assert "## Unstable tests" not in report


def test_the_report_lists_unstable_tests_by_name() -> None:
    runs = [Run([result("a", PASSED)], 1.0), Run([result("a", FAILED)], 1.0)]

    report = render_markdown(summarize(runs))

    assert "## Unstable tests" in report
    assert "`a`" in report


def test_an_empty_run_has_a_zero_flaky_rate() -> None:
    summary = summarize([Run([], 0.0)])

    assert summary.flaky_rate == 0.0


@pytest.mark.parametrize("seconds", [0.0, 1.5])
def test_durations_are_kept_per_test(seconds: float) -> None:
    summary = summarize([Run([result("a", PASSED, seconds)], seconds)])

    assert summary.slowest[0].seconds == seconds


def test_every_exchange_is_passed_to_the_registered_listeners() -> None:
    seen: list[int] = []

    def listener(response: httpx.Response) -> None:
        seen.append(response.status_code)

    EXCHANGE_LISTENERS.append(listener)
    try:
        with respx.mock:
            respx.get("http://toolshop.test/ok").mock(return_value=httpx.Response(204))
            ApiClient("http://toolshop.test").get("/ok")
    finally:
        EXCHANGE_LISTENERS.remove(listener)

    assert seen == [204]


def test_an_upload_is_reported_without_reading_its_stream() -> None:
    captured: list[httpx.Response] = []
    EXCHANGE_LISTENERS.append(captured.append)
    try:
        with respx.mock:
            respx.post("http://toolshop.test/upload").mock(
                return_value=httpx.Response(200, json={})
            )
            ApiClient("http://toolshop.test").post(
                "/upload", files={"file": ("note.txt", b"", "text/plain")}
            )
    finally:
        EXCHANGE_LISTENERS.remove(captured.append)

    attachments = exchange_attachments(captured[0])

    assert "not recorded" in attachments[0].text
    assert step_title(captured[0]).startswith("POST /upload -> 200")


def test_a_failing_listener_does_not_break_the_request(caplog: pytest.LogCaptureFixture) -> None:
    def broken(response: httpx.Response) -> None:
        raise RuntimeError("report glue exploded")

    EXCHANGE_LISTENERS.append(broken)
    try:
        with respx.mock:
            respx.get("http://toolshop.test/ok").mock(return_value=httpx.Response(200, json={}))
            response = ApiClient("http://toolshop.test").get("/ok")
    finally:
        EXCHANGE_LISTENERS.remove(broken)

    assert response.status_code == 200
    assert "exchange listener" in caplog.text
