FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN groupadd --system --gid 10001 clinicflow \
    && useradd --system --uid 10001 --gid 10001 --no-create-home --home-dir /app clinicflow

WORKDIR /app

COPY pyproject.toml ./
RUN pip install --no-cache-dir .

COPY . .

RUN mkdir -p /app/var/dev_mail \
    && chown -R clinicflow:clinicflow /app/var

USER clinicflow

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
