"""Regression checks for the runtime's TLS trust roots without Certifi/Requests."""
from __future__ import annotations

import importlib.util
import ssl
from pathlib import Path


def test_runtime_uses_secure_httpx_and_botocore_tls_without_certifi():
    # The application has no Requests or Hugging Face client call sites. Their
    # direct pins were removed rather than accepting MPL terms or bypassing CI.
    assert importlib.util.find_spec("requests") is None
    assert importlib.util.find_spec("certifi") is None
    assert importlib.util.find_spec("huggingface_hub") is None

    # HTTPX (used by OpenAI/Anthropic/Google API clients) follows Python's
    # system OpenSSL trust store and keeps certificate/hostname verification.
    from httpx._config import create_ssl_context

    httpx_context = create_ssl_context(verify=True)
    assert httpx_context.verify_mode == ssl.CERT_REQUIRED
    assert httpx_context.check_hostname is True

    # Botocore uses its own bundled CA bundle when the optional Certifi package
    # is absent. This preserves verified S3 TLS without a Certifi dependency.
    from botocore.httpsession import DEFAULT_CA_BUNDLE, where

    ca_bundle = Path(where())
    assert str(ca_bundle) == DEFAULT_CA_BUNDLE
    assert ca_bundle.is_file()
    assert ca_bundle.stat().st_size > 0

    # urllib3-backed transports (including Sentry and Google auth) must
    # retain certificate verification when Certifi is absent.
    from urllib3.util.ssl_ import create_urllib3_context

    urllib3_context = create_urllib3_context()
    assert urllib3_context.verify_mode == ssl.CERT_REQUIRED

    system_context = ssl.create_default_context()
    assert system_context.verify_mode == ssl.CERT_REQUIRED
    assert system_context.check_hostname is True
