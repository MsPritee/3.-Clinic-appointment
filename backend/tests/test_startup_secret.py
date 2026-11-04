"""SR-01: production signing-secret startup guard.

The guard is tested directly on ``Settings`` and through the application
startup boundary (``create_app`` plus a subprocess import smoke test). None of
these tests connect to PostgreSQL; the guard runs before any session is used.
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest

from app.core.config import Settings

CONFIG_DEFAULT = "development-only-change-me-please-use-a-long-random-value"
ENV_EXAMPLE_PLACEHOLDER = "change-me-in-production-please-use-a-long-random-value"
STRONG_SECRET = "0123456789abcdef" * 4  # 64 chars, no placeholder markers
BACKEND_DIR = Path(__file__).resolve().parents[1]


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {"_env_file": None, "environment": "production"}
    values.update(overrides)
    return Settings(**values)


@pytest.mark.parametrize(
    "placeholder",
    [
        CONFIG_DEFAULT,
        ENV_EXAMPLE_PLACEHOLDER,
        "change-me",
        "changeme-please",
        "example-secret-value",
        "test-secret-for-production",
        "your-secret-here",
    ],
)
def test_production_placeholder_is_rejected(placeholder: str) -> None:
    with pytest.raises(RuntimeError) as excinfo:
        _settings(secret_key=placeholder)

    assert type(excinfo.value) is RuntimeError
    assert placeholder not in str(excinfo.value)


def test_production_missing_secret_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    # With no environment value, pydantic-settings falls back to the built-in
    # development placeholder; the guard must still refuse to start.
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.delenv("ENVIRONMENT", raising=False)

    with pytest.raises(RuntimeError, match="placeholder") as excinfo:
        Settings(_env_file=None, environment="production")
    assert CONFIG_DEFAULT not in str(excinfo.value)


@pytest.mark.parametrize("secret", ["", "   ", "\t\n  "])
def test_production_empty_or_whitespace_secret_is_rejected(secret: str) -> None:
    with pytest.raises(RuntimeError, match="SECRET_KEY is not set"):
        _settings(secret_key=secret)


def test_production_short_secret_is_rejected() -> None:
    short = "a" * 31
    with pytest.raises(RuntimeError, match="too short") as excinfo:
        _settings(secret_key=short)
    assert short not in str(excinfo.value)


def test_production_strong_secret_is_accepted() -> None:
    configured = _settings(secret_key=STRONG_SECRET)
    assert configured.secret_key == STRONG_SECRET
    assert configured.is_production is True


@pytest.mark.parametrize("environment", ["production", "PRODUCTION", "staging", "Staging"])
def test_production_detection_includes_staging(environment: str) -> None:
    with pytest.raises(RuntimeError, match="placeholder"):
        _settings(environment=environment, secret_key=ENV_EXAMPLE_PLACEHOLDER)


@pytest.mark.parametrize("environment", ["development", "test", "local"])
def test_non_production_placeholder_remains_allowed(environment: str) -> None:
    configured = _settings(environment=environment, secret_key=CONFIG_DEFAULT)
    assert configured.secret_key == CONFIG_DEFAULT


def test_exception_never_echoes_the_configured_secret() -> None:
    # A unique marker makes an accidental leak unambiguous.
    supplied = "SHORT-SECRET-MARKER-0123456789"  # under the 32-char floor
    with pytest.raises(RuntimeError) as excinfo:
        _settings(secret_key=supplied)
    message = str(excinfo.value)
    assert supplied not in message
    assert "0123456789" not in message


def test_create_app_validates_before_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.main import create_app

    calls: list[str] = []

    def _reject(self: Settings) -> None:
        calls.append("validated")
        raise RuntimeError("Refusing to start: test guard")

    monkeypatch.setattr(Settings, "validate_startup_secret", _reject)

    with pytest.raises(RuntimeError, match="test guard"):
        create_app()
    assert calls == ["validated"]


def test_production_import_fails_before_serving() -> None:
    """Importing the application with an unsafe secret exits non-zero."""
    env = os.environ.copy()
    env.update(
        {
            "ENVIRONMENT": "production",
            "SECRET_KEY": CONFIG_DEFAULT,
            "PYTHONPATH": str(BACKEND_DIR),
        }
    )
    completed = subprocess.run(
        [sys.executable, "-c", "import app.main"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert completed.returncode != 0
    output = completed.stdout + completed.stderr
    assert "Refusing to start" in output
    assert CONFIG_DEFAULT not in output
