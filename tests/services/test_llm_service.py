
from app.services.ai.llm_service import _classify_error


class FakeRateLimitError(Exception):
    status_code = 429


class FakeServerError(Exception):
    status_code = 503


class FakePermanentError(Exception):
    status_code = 400


def test_classify_rate_limit():
    assert _classify_error(FakeRateLimitError()) == "rate_limit"


def test_classify_temporary_server_error():
    assert _classify_error(FakeServerError()) == "temporary"


def test_classify_permanent_error():
    assert _classify_error(FakePermanentError()) == "permanent"


def test_classify_timeout():
    assert _classify_error(TimeoutError()) == "timeout"
