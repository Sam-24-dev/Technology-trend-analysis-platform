"""Quota, backoff and error handling of the Stack Exchange count queries.

The transport and the clock are simulated: no test may reach the network.
"""
import json
import logging
import traceback

import pytest
import requests

import stackoverflow_etl
from exceptions import ETLExtractionError
from stackoverflow_etl import StackOverflowETL

SENTINEL = "SO_SENTINEL_KEY"


class Reply:
    def __init__(self, body=None, status=200, headers=None):
        self.status_code = status
        self.headers = headers or {}
        self.text = body if isinstance(body, str) else json.dumps(body)

    def json(self):
        return json.loads(self.text)


def counted(total, **fields):
    return Reply({"total": total, "quota_max": 10000, "quota_remaining": 9000, **fields})


def api_error(error_id, name, **fields):
    return Reply({"error_id": error_id, "error_name": name, **fields}, status=400)


class Api:
    """Scripted replies plus a clock that only advances through sleep()."""

    def __init__(self):
        self.now = 1000.0
        self.replies = []
        self.calls = []
        self.default = None

    def sleep(self, seconds):
        assert seconds >= 0
        self.now += seconds

    def get(self, url, params=None, timeout=None):
        self.calls.append((self.now, dict(params)))
        reply = self.replies.pop(0) if self.replies else self.default
        assert reply is not None, "unexpected request"
        if isinstance(reply, Exception):
            raise reply
        return reply

    def gaps(self):
        return [later[0] - earlier[0] for earlier, later in zip(self.calls, self.calls[1:])]


@pytest.fixture
def api(monkeypatch):
    fake = Api()
    monkeypatch.setattr(stackoverflow_etl.requests, "get", fake.get)
    monkeypatch.setattr(stackoverflow_etl.time, "sleep", fake.sleep)
    monkeypatch.setattr(stackoverflow_etl.time, "monotonic", lambda: fake.now)
    return fake


def ask(extractor, tag="python"):
    return extractor.get_total_count({"site": "stackoverflow", "tagged": tag})


def test_query_asks_for_quota_fields_and_no_question_items(api):
    api.replies = [counted(7)]
    assert ask(StackOverflowETL(strict_recovery=True)) == 7
    params = api.calls[0][1]
    assert params["filter"] == "!nNPvSNVZJS"
    assert params["pagesize"] == 0


def test_backoff_delays_the_next_call_even_from_another_query(api):
    api.replies = [counted(1, backoff=7), counted(2), counted(3)]
    extractor = StackOverflowETL(strict_recovery=True)
    assert [ask(extractor, tag) for tag in ("python", "go", "java")] == [1, 2, 3]
    assert api.gaps() == [7, 0]


def test_backoff_already_elapsed_adds_no_wait(api):
    api.replies = [counted(1, backoff=7), counted(2)]
    extractor = StackOverflowETL(strict_recovery=True)
    ask(extractor)
    api.now += 30
    before = api.now
    ask(extractor, "go")
    assert api.now == before


def test_backoff_sent_with_an_error_is_respected_before_retrying(api):
    api.replies = [api_error(503, "temporarily_unavailable", backoff=9), counted(4)]
    assert ask(StackOverflowETL(strict_recovery=True)) == 4
    assert api.gaps() == [9]


def test_excessive_backoff_keeps_the_answer_and_stops_the_next_call(api):
    api.replies = [counted(5, backoff=3600)]
    extractor = StackOverflowETL(strict_recovery=True)
    assert ask(extractor) == 5
    with pytest.raises(ETLExtractionError, match="wait"):
        ask(extractor, "go")
    assert len(api.calls) == 1 and api.now == 1000.0


@pytest.mark.parametrize("backoff", [-1, "10", 2.5, True])
def test_unreadable_backoff_fails(api, backoff):
    api.replies = [counted(5, backoff=backoff)]
    with pytest.raises(ETLExtractionError, match="backoff"):
        ask(StackOverflowETL(strict_recovery=True))


def test_exhausted_quota_keeps_the_answer_and_sends_nothing_more(api):
    api.replies = [counted(5, quota_remaining=0)]
    extractor = StackOverflowETL()
    assert ask(extractor) == 5
    with pytest.raises(ETLExtractionError, match="quota"):
        ask(extractor, "go")
    assert len(api.calls) == 1


def test_strict_run_stops_early_when_quota_cannot_cover_it(api):
    api.replies = [counted(5, quota_remaining=20)]
    with pytest.raises(ETLExtractionError, match="quota"):
        ask(StackOverflowETL(strict_recovery=True))
    assert len(api.calls) == 1


def test_legacy_run_uses_whatever_quota_is_left(api):
    api.replies = [counted(5, quota_remaining=20)]
    assert ask(StackOverflowETL()) == 5


@pytest.mark.parametrize("reply", [
    api_error(502, "throttle_violation"),
    api_error(400, "bad_parameter"),
    api_error(405, "key_required"),
    Reply("Forbidden", status=403),
    Reply("Too Many Requests", status=429),
    Reply("Too Many Requests", status=429, headers={"Retry-After": "²"}),
    Reply("Too Many Requests", status=429, headers={"Retry-After": "86400"}),
])
def test_refusals_are_never_retried(api, reply):
    api.replies = [reply]
    extractor = StackOverflowETL()
    with pytest.raises(ETLExtractionError):
        ask(extractor)
    assert len(api.calls) == 1


@pytest.mark.parametrize("reply", [
    api_error(502, "throttle_violation"),
    Reply("Too Many Requests", status=429),
])
def test_throttling_blocks_later_queries_without_requests(api, reply):
    api.replies = [reply]
    extractor = StackOverflowETL()
    for tag in ("python", "go"):
        with pytest.raises(ETLExtractionError):
            ask(extractor, tag)
    assert len(api.calls) == 1


def test_http_429_honors_retry_after(api):
    api.replies = [Reply("slow down", status=429, headers={"Retry-After": "45"}), counted(8)]
    assert ask(StackOverflowETL(strict_recovery=True)) == 8
    assert api.gaps() == [45]


@pytest.mark.parametrize("failure", [
    requests.exceptions.ConnectionError("reset"),
    requests.exceptions.Timeout("slow"),
    Reply("Bad Gateway", status=502),
    api_error(500, "internal_error"),
    Reply("<html>truncated", status=200),
])
def test_transient_failures_are_retried_a_bounded_number_of_times(api, failure):
    api.replies = [failure, counted(3)]
    assert ask(StackOverflowETL(strict_recovery=True)) == 3
    assert len(api.calls) == 2 and api.gaps()[0] > 0

    api.calls.clear()
    api.default = failure
    with pytest.raises(ETLExtractionError):
        ask(StackOverflowETL(strict_recovery=True))
    assert len(api.calls) == stackoverflow_etl.HTTP_MAX_RETRIES


@pytest.mark.parametrize("body", [{}, {"total": None}, {"total": "12"}, [1]])
@pytest.mark.parametrize("strict", [False, True])
def test_missing_or_invalid_total_is_never_a_zero(api, strict, body):
    api.replies = [Reply(body)]
    with pytest.raises(ETLExtractionError, match="invalid total"):
        ask(StackOverflowETL(strict_recovery=strict))


@pytest.mark.parametrize("failure", [
    requests.exceptions.ConnectionError(f"https://api.stackexchange.com/?key={SENTINEL}"),
    api_error(400, "bad_parameter", error_message=f"key {SENTINEL} is invalid"),
    api_error(400, SENTINEL),
    Reply(f"<html>{SENTINEL}</html>", status=500),
])
def test_key_and_error_bodies_never_reach_logs_or_exceptions(api, monkeypatch, caplog, failure):
    monkeypatch.setattr(stackoverflow_etl, "SO_API_KEY", SENTINEL)
    api.default = failure
    caplog.set_level(logging.DEBUG)
    with pytest.raises(ETLExtractionError) as raised:
        ask(StackOverflowETL(strict_recovery=True))
    shown = "".join(traceback.format_exception(raised.value))
    assert SENTINEL not in caplog.text + shown


def run_full(monkeypatch, tmp_path):
    extractor = StackOverflowETL(strict_recovery=True)
    written = []
    monkeypatch.setattr(extractor, "configurar_logging", lambda: None)
    monkeypatch.setattr(extractor, "guardar_csv", lambda df, name: written.append(name))
    monkeypatch.setattr(stackoverflow_etl, "SO_TRENDS_METADATA_PATH", tmp_path / "series.json")
    return extractor, written


def test_full_strict_run_sends_exactly_the_planned_queries(api, monkeypatch, tmp_path):
    extractor, written = run_full(monkeypatch, tmp_path)
    api.default = counted(10)
    extractor.extraer_volumen_preguntas()
    extractor.calcular_tasa_aceptacion()
    extractor.generar_tendencias_mensuales()
    assert written == ["so_volumen", "so_aceptacion", "so_tendencias"]
    assert len(api.calls) == extractor._planned_queries()
    assert len({tuple(sorted(params.items())) for _, params in api.calls}) == len(api.calls)


def test_throttling_midway_fails_the_strict_run_without_later_datasets(api, monkeypatch, tmp_path):
    extractor, written = run_full(monkeypatch, tmp_path)
    volume = len(extractor._volume_languages())
    api.replies = [counted(10)] * (volume + 3) + [api_error(502, "throttle_violation")]
    with pytest.raises(SystemExit) as stopped:
        extractor.ejecutar()
    assert stopped.value.code == 1
    assert written == ["so_volumen"]
    assert len(api.calls) == volume + 4
    assert not (tmp_path / "series.json").exists()
