"""Regression contracts for backend-owned refresh cookies and shared auth throttling."""
import ast
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit

from starlette.responses import Response


SOURCE = Path("app/api/auth.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)


def _function(name):
    return next(node for node in TREE.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name)


def _run_isolated(name, namespace):
    module = ast.Module(body=[_function(name)], type_ignores=[])
    exec(compile(module, "app/api/auth.py", "exec"), namespace)
    return namespace[name]


def test_refresh_cookie_is_http_only_secure_strict_and_auth_path_scoped(monkeypatch):
    settings = SimpleNamespace(REFRESH_TOKEN_EXPIRE_DAYS=7, is_production_runtime=True)
    set_cookie = _run_isolated("_set_refresh_cookie", {"get_settings": lambda: settings, "Response": Response})
    response = Response()
    set_cookie(response, "opaque-refresh-value")
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "secure" in cookie
    assert "samesite=strict" in cookie
    assert "path=/api/v1/auth" in cookie
    assert "opaque-refresh-value" in cookie


def test_refresh_cookie_clear_uses_matching_scope_and_security_flags():
    settings = SimpleNamespace(is_production_runtime=True)
    clear_cookie = _run_isolated("_clear_refresh_cookie", {"get_settings": lambda: settings, "Response": Response})
    response = Response()
    clear_cookie(response)
    cookie = response.headers["set-cookie"].lower()
    assert "nlc_refresh_token=" in cookie
    assert "max-age=0" in cookie
    assert "httponly" in cookie
    assert "secure" in cookie
    assert "samesite=strict" in cookie
    assert "path=/api/v1/auth" in cookie


def test_production_rate_limiter_requires_dedicated_shared_redis():
    resolve = _run_isolated("_limiter_storage_uri", {"urlsplit": urlsplit})
    production = SimpleNamespace(REDIS_URL="", is_production_runtime=True)
    try:
        resolve(production)
    except RuntimeError as exc:
        assert "dedicated REDIS_URL" in str(exc)
    else:
        raise AssertionError("Production must not silently use process-local rate limits")

    production.REDIS_URL = "amqp://broker.example"
    try:
        resolve(production)
    except RuntimeError as exc:
        assert "redis://" in str(exc)
    else:
        raise AssertionError("A non-Redis Celery broker must not be accepted as limiter storage")

    production.REDIS_URL = "rediss://redis.example:6379/0"
    assert resolve(production) == production.REDIS_URL


def test_login_2fa_refresh_logout_and_signup_never_return_refresh_token_json():
    response_models = {
        node.name: node for node in TREE.body
        if isinstance(node, ast.ClassDef) and node.name in {"LoginResponse", "RefreshResponse"}
    }
    for model in response_models.values():
        assert "refresh_token" not in {
            node.target.id for node in model.body
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
        }

    required_cookie_issuers = {"login", "verify_2fa", "refresh_token"}
    functions = {
        node.name: node for node in TREE.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    for name in required_cookie_issuers:
        source = ast.get_source_segment(SOURCE, functions[name])
        assert "_set_refresh_cookie(response" in source, name
        assert '"refresh_token":' not in source, name

    refresh = ast.get_source_segment(SOURCE, functions["refresh_token"])
    assert "request.cookies.get(REFRESH_COOKIE_NAME)" in refresh
    assert "consume_refresh_token" in refresh
    assert "_set_refresh_cookie(response, new_refresh)" in refresh

    logout = ast.get_source_segment(SOURCE, functions["logout"])
    assert "request.cookies.get(REFRESH_COOKIE_NAME)" in logout
    assert "_clear_refresh_cookie(response)" in logout
    assert "body.refresh_token" not in logout


def test_refresh_and_logout_enforce_allowed_browser_origin():
    functions = {
        node.name: node for node in TREE.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    for name in ("refresh_token", "logout"):
        source = ast.get_source_segment(SOURCE, functions[name])
        assert "_require_same_origin(request)" in source


def test_auth_sensitive_routes_have_route_specific_shared_rate_limits():
    functions = {
        node.name: node for node in TREE.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    expected = {
        "login": "10/minute",
        "verify_2fa": "5/minute",
        "confirm_2fa_setup": "5/minute",
        "refresh_token": "10/minute",
        "signup": "3/hour",
    }
    for name, limit in expected.items():
        decorators = [ast.get_source_segment(SOURCE, item) for item in functions[name].decorator_list]
        assert any(limit in decorator for decorator in decorators), name


def test_public_signup_is_controlled_only_by_the_switch():
    functions = {
        node.name: node for node in TREE.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    signup = ast.get_source_segment(SOURCE, functions["signup"])
    assert "cfg.is_production_runtime" not in signup
    assert "cfg.ALLOW_PUBLIC_SIGNUP" in signup
    assert "IntegrityError" in signup
    assert "await db.rollback()" in signup
    assert '"message": "If registration is enabled' in signup
    assert "create_access_token" not in signup
    assert "_set_refresh_cookie" not in signup
    assert "scalar_one_or_none" not in signup
    assert '@router.post("/signup", status_code=202' in SOURCE


def test_production_cors_and_operational_endpoints_fail_closed():
    config = Path("app/core/config.py").read_text(encoding="utf-8")
    main = Path("app/main.py").read_text(encoding="utf-8")
    assert "Production ALLOWED_ORIGINS entries must be exact HTTPS origins" in config
    assert 'or "*" in origin' in config
    assert "openapi_url=None if settings.is_production_runtime" in main
    assert "docs_url=None if settings.is_production_runtime" in main
    assert "redoc_url=None if settings.is_production_runtime" in main
    assert "metrics_enabled = settings.METRICS_ENABLED" in main
    assert "if metrics_enabled and not settings.is_production_runtime:" in main
    assert "METRICS_ENABLED: bool = False" in config
    assert main.count("if settings.is_production_runtime:") >= 2
    assert "client_ip=" not in main


def test_signup_response_is_identical_for_insert_and_unique_conflict():
    functions = {
        node.name: node for node in TREE.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    signup = ast.get_source_segment(SOURCE, functions["signup"])
    assert "except IntegrityError:" in signup
    assert "await db.rollback()" in signup
    assert signup.count('"message": "If registration is enabled') == 1
    assert "return {" in signup


def test_signup_and_cors_use_validated_settings_fields():
    config = Path("app/core/config.py").read_text(encoding="utf-8")
    assert "ALLOW_PUBLIC_SIGNUP: bool = False" in config
    assert 'ALLOWED_ORIGINS: str = "https://nlc-frontend.vercel.app"' in config
    assert "origins_str = self.ALLOWED_ORIGINS" in config
    assert 'os.getenv("ALLOWED_ORIGINS"' not in config


def test_root_service_descriptor_reports_runtime_docs_state():
    main = Path("app/main.py").read_text(encoding="utf-8")
    assert '"docs": "/api/v1/docs" if not settings.is_production_runtime else "disabled in production"' in main
