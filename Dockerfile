FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DINUS_CONTENT_ROOT=/app \
    DINUS_STATE_DIR=/state

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src

RUN pip install --no-cache-dir .

RUN groupadd --gid 10001 dinus \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin dinus \
    && mkdir -p /state \
    && chown dinus:dinus /state \
    && chmod 700 /state

COPY --chown=dinus:dinus data ./data
COPY --chown=dinus:dinus assets ./assets

USER dinus

VOLUME ["/state"]

CMD ["python", "-m", "dinus_bot"]
