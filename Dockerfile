# Subvocal (subvocal) — containerized dev & runtime manifest.
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src/ ./src/

FROM base AS test
COPY tests/ ./tests/
RUN pip install --no-cache-dir -e ".[dev]" || pip install --no-cache-dir pytest
CMD ["python3", "-m", "unittest", "discover", "-s", "tests"]

FROM base AS runtime
RUN pip install --no-cache-dir --no-deps -e .
CMD ["python3", "-c", "import src.core; print('subvocal: ready')"]
