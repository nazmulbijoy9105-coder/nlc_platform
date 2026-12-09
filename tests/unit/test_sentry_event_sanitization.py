"""Sentry filtering must preserve real errors while protecting request credentials."""
from app.core.sentry import sentry_before_send


def test_expected_legal_gate_http_exception_is_not_reported_as_application_error():
    event = {
        "exception": {
            "values": [
                {
                    "type": "HTTPException",
                    "value": (
                        "503: Commercial engagements are withheld because product scoring is disabled."
                    ),
                }
            ]
        }
    }

    assert sentry_before_send(event, {}) is None


def test_exact_calendar_definition_permission_gate_is_not_reported():
    from app.core.legal_gate_messages import CALENDAR_DEFINITIONS_UNAVAILABLE

    event = {
        "exception": {
            "values": [
                {
                    "type": "PermissionError",
                    "value": CALENDAR_DEFINITIONS_UNAVAILABLE,
                }
            ]
        }
    }

    assert sentry_before_send(event, {}) is None


def test_unrelated_permission_error_is_retained():
    event = {
        "exception": {
            "values": [
                {
                    "type": "PermissionError",
                    "value": "User is not allowed to access this company.",
                }
            ]
        }
    }

    assert sentry_before_send(event, {}) is event


def test_unexpected_database_error_is_retained_and_sensitive_values_are_redacted():
    event = {
        "request": {
            "headers": {
                "Authorization": "Bearer top.secret.token",
                "Cookie": "session=private",
                "Accept": "application/json",
            }
        },
        "exception": {
            "values": [
                {
                    "type": "MultipleResultsFound",
                    "value": "Multiple rows were found when one or none was required",
                    "stacktrace": {
                        "frames": [
                            {
                                "vars": {
                                    "scope": {
                                        "headers": [
                                            (b"authorization", b"Bearer nested.secret.token"),
                                            (b"accept", b"application/json"),
                                        ]
                                    }
                                }
                            }
                        ]
                    },
                }
            ]
        },
    }

    result = sentry_before_send(event, {})

    assert result is event
    assert result["request"]["headers"]["Authorization"] == "[Filtered]"
    assert result["request"]["headers"]["Cookie"] == "[Filtered]"
    assert result["request"]["headers"]["Accept"] == "application/json"
    nested_headers = result["exception"]["values"][0]["stacktrace"]["frames"][0]["vars"]["scope"]["headers"]
    assert nested_headers[0][1] == "[Filtered]"
    assert nested_headers[1][1] == b"application/json"
    assert "top.secret.token" not in repr(result)
    assert "nested.secret.token" not in repr(result)


def test_unexpected_http_503_is_not_suppressed():
    event = {
        "exception": {
            "values": [
                {
                    "type": "HTTPException",
                    "value": "503: Database temporarily unavailable",
                }
            ]
        }
    }

    assert sentry_before_send(event, {}) is event
