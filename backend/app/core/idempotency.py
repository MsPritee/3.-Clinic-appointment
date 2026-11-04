"""
Idempotency middleware for safe retry of write operations.

This middleware ensures that operations like appointment creation and payment recording
can be safely retried without causing duplicate data or side effects.

Usage:
    @idempotent_operation(scope="appointment", ttl_seconds=3600)
    def create_appointment(...):
        ...

The middleware:
1. Extracts an idempotency key from the request header
2. Checks if the key has been used before
3. If yes, returns the cached response
4. If no, executes the operation and caches the response
"""
import hashlib
import json
from functools import wraps
from typing import Any

from fastapi import HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.db.session import get_db


def compute_request_hash(request: Request) -> str:
    """
    Compute a hash of the request for idempotency checking.

    Includes method, path, and body to ensure identical requests get the same hash.
    """
    body = request.body()
    if isinstance(body, bytes):
        body_str = body.decode("utf-8")
    else:
        body_str = str(body)

    hash_input = f"{request.method}:{request.url.path}:{body_str}"
    return hashlib.sha256(hash_input.encode()).hexdigest()


def check_idempotency(
    db: Session,
    scope: str,
    key: str,
) -> dict[str, Any] | None:
    """
    Check if an idempotency key has been used before.

    Returns the cached response if the key exists, None otherwise.
    """
    from sqlalchemy import text

    result = db.execute(
        text("""
            SELECT response_json, status_code
            FROM idempotency_keys
            WHERE scope = :scope AND key = :key AND expires_at > NOW()
            FOR UPDATE
        """),
        {"scope": scope, "key": key}
    ).fetchone()

    if result:
        response_json = result[0]
        status_code = result[1]
        if response_json:
            return {"response": json.loads(response_json), "status_code": status_code}
    return None


def store_idempotency(
    db: Session,
    scope: str,
    key: str,
    request_hash: str,
    response: dict[str, Any],
    status_code: int,
    ttl_seconds: int = 3600,
) -> None:
    """
    Store the response for an idempotency key.

    If the key already exists with a different hash, raise a conflict error.
    """
    from sqlalchemy import text

    try:
        db.execute(
            text("""
                INSERT INTO idempotency_keys (scope, key, request_hash, response_json, status_code, expires_at)
                VALUES (:scope, :key, :request_hash, :response_json, :status_code, NOW() + INTERVAL '1 second' * :ttl)
            """),
            {
                "scope": scope,
                "key": key,
                "request_hash": request_hash,
                "response_json": json.dumps(response),
                "status_code": status_code,
                "ttl": ttl_seconds,
            }
        )
        db.commit()
    except Exception:
        # Key already exists - check if it's the same request
        existing = db.execute(
            text("""
                SELECT request_hash FROM idempotency_keys
                WHERE scope = :scope AND key = :key
            """),
            {"scope": scope, "key": key}
        ).fetchone()

        if existing and existing[0] != request_hash:
            db.rollback()
            raise HTTPException(
                status_code=409,
                detail="Idempotency key already used with different request parameters"
            )
        db.rollback()


def idempotent_operation(scope: str, ttl_seconds: int = 3600):
    """
    Decorator to make an endpoint idempotent.

    Args:
        scope: The scope for the idempotency key (e.g., "appointment", "payment")
        ttl_seconds: How long to cache the response (default: 1 hour)

    Example:
        @router.post("/appointments")
        @idempotent_operation(scope="appointment", ttl_seconds=3600)
        def create_appointment(
            request: Request,
            db: Session = Depends(get_db),
            ...
        ):
            ...
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Extract request from kwargs
            request = kwargs.get("request")
            if not request:
                raise ValueError("Request object must be passed to idempotent operation")

            # Extract idempotency key from header
            idempotency_key = request.headers.get("Idempotency-Key")
            if not idempotency_key:
                # If no key provided, execute normally (not idempotent)
                return func(*args, **kwargs)

            # Get database session
            db = kwargs.get("db")
            if not db:
                raise ValueError("Database session must be passed to idempotent operation")

            # Compute request hash
            request_hash = compute_request_hash(request)

            # Check if key has been used
            cached = check_idempotency(db, scope, idempotency_key)
            if cached:
                # Return cached response
                return Response(
                    content=json.dumps(cached["response"]),
                    status_code=cached["status_code"],
                    media_type="application/json"
                )

            # Execute the operation
            result = func(*args, **kwargs)

            # Cache the response
            if isinstance(result, Response):
                response_data = result.body.decode("utf-8")
                status_code = result.status_code
            else:
                response_data = json.dumps(result)
                status_code = 200

            try:
                response_dict = json.loads(response_data)
            except:
                response_dict = {"data": response_data}

            store_idempotency(
                db,
                scope,
                idempotency_key,
                request_hash,
                response_dict,
                status_code,
                ttl_seconds,
            )

            return result

        return wrapper
    return decorator
