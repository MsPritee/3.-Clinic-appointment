from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

# Production signing secrets must be long enough to resist guessing. The
# security design uses a 32-byte floor; a 32-character floor is at least as
# strict for ASCII secrets and is the contract documented for operators.
_MIN_SECRET_LENGTH = 32

# Exact public values observed in the repository. Keep these in sync with
# ``.env.example`` and the development default below; both must stay rejected.
_KNOWN_PLACEHOLDER_SECRETS = frozenset(
    {
        "development-only-change-me-please-use-a-long-random-value",
        "change-me-in-production-please-use-a-long-random-value",
    }
)

# Substrings that only appear in example/placeholder secrets. A real random
# secret is extremely unlikely to contain one of these.
_PLACEHOLDER_MARKERS = (
    "change-me",
    "changeme",
    "change_me",
    "development-only",
    "placeholder",
    "insecure",
    "example-secret",
    "test-secret",
    "replace-me",
    "your-secret",
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: str = "development"
    # Runtime URL: must use the restricted application role (no SUPERUSER/BYPASSRLS).
    database_url: str = "postgresql+psycopg://clinicflow:clinicflow@localhost:5432/clinicflow"
    # Migration/admin URL: used only by Alembic and seed/admin tooling. Defaults to
    # the runtime URL so existing single-role setups keep working.
    database_migration_url: str = ""
    # Role that owns the migrations and grants on restricted application roles.
    database_runtime_role: str = ""
    # Dedicated credential for platform-administration routes (SR-02 Phase 0.2).
    # Empty means those routes fail closed. It must never fall back to
    # ``database_url``: the clinic runtime credential cannot execute F12-F15.
    database_platform_url: str = ""
    # Dedicated credential for the password-hash lookup only (SR-02 Phase 0.3).
    # It must use the ``clinicflow_auth`` role and is used for F1 alone. Empty
    # means sign-in fails closed with 503; it never falls back to
    # ``database_url``, which is explicitly denied F1.
    database_auth_url: str = ""
    # Dedicated credential for the central authentication outbox worker (AF-14).
    # It must use the ``clinicflow_auth_worker`` role, which has no memberships,
    # no BYPASSRLS and no access to tenant notifications. Empty means central
    # authentication delivery is disabled and the worker fails closed; it never
    # falls back to ``database_url``.
    database_auth_worker_url: str = ""
    # A1.1: dedicated zero-grant public credential. It exists so the migration can
    # create the role and privilege tests can connect as it. Public routes still
    # use the runtime credential until A1.2 is separately authorised; this value
    # must never fall back to ``database_url``.
    database_public_url: str = ""
    database_public_password: str = ""
    # Operator-declared PostgreSQL pooling mode (IR-09 / D-11). OD-8 = SESSION:
    # only "session" pooling is approved. Empty means undeclared (accepted but
    # production deployments must declare "session"). "transaction" and
    # "statement" are rejected because they break request-context affinity.
    database_pooling_mode: str = ""
    secret_key: str = "development-only-change-me-please-use-a-long-random-value"
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    frontend_origins: str = "http://localhost:5173"
    cookie_secure: bool = False
    cookie_samesite: str = "lax"
    demo_password: str = "DemoPass123!"
    # Dedicated secret for encrypting auth-token outbox payloads (AF-14).
    # Empty means derive from SECRET_KEY; never store the key in the database.
    auth_outbox_key: str = ""
    # Comma-separated, decryption-only key materials kept during rotation.
    auth_outbox_previous_keys: str = ""

    def __init__(self, **data: object) -> None:
        super().__init__(**data)
        # Constructing settings in a production-like environment must fail
        # closed, so every entry point that loads configuration (API, worker,
        # CLI, Alembic) is covered without depending on the FastAPI lifespan.
        self.validate_startup_secret()

    def validate_startup_secret(self) -> None:
        """Reject unsafe signing secrets in production-like environments.

        Raises ``RuntimeError`` with a fixed message. The configured value,
        its length, and any prefix/suffix are deliberately never included, so
        this guard cannot leak the secret through logs or crash output.
        """
        if not self.is_production:
            return

        value = (self.secret_key or "").strip()
        if not value:
            raise RuntimeError(
                "Refusing to start: SECRET_KEY is not set. Configure a random "
                f"signing secret of at least {_MIN_SECRET_LENGTH} characters."
            )
        if value in _KNOWN_PLACEHOLDER_SECRETS or any(
            marker in value.lower() for marker in _PLACEHOLDER_MARKERS
        ):
            raise RuntimeError(
                "Refusing to start: SECRET_KEY is a known public example or "
                "placeholder value. Configure a unique random signing secret."
            )
        if len(value) < _MIN_SECRET_LENGTH:
            raise RuntimeError(
                "Refusing to start: SECRET_KEY is too short. Configure a random "
                f"signing secret of at least {_MIN_SECRET_LENGTH} characters."
            )

    def validate_pooling_mode(self) -> None:
        """Fail closed on an invalid declared pooling mode.

        OD-8 = SESSION: only ``session`` pooling is approved. In production a
        missing/empty declaration is also rejected (no silent fallback). Outside
        production an empty declaration is accepted as "undeclared" for local
        development, but any non-empty value other than ``session`` is rejected
        everywhere.
        """
        declared = (self.database_pooling_mode or "").strip().lower()
        if not self.is_production:
            if declared and declared != "session":
                raise RuntimeError(
                    "Refusing to start: DATABASE_POOLING_MODE must be 'session' "
                    "(or empty for undeclared local development)."
                )
            return
        if declared != "session":
            raise RuntimeError(
                "Refusing to start: DATABASE_POOLING_MODE must be 'session' in "
                "production. Empty, transaction, statement and unknown modes are "
                "not permitted (OD-8 = SESSION)."
            )
        return

    @property
    def is_production(self) -> bool:
        return self.environment.lower() in {"production", "staging"}

    @property
    def migration_database_url(self) -> str:
        """URL used for schema migrations and seeding, never for app requests."""
        return self.database_migration_url or self.database_url

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.frontend_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
