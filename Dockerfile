# Subvocal (subvocal) — containerized dev & runtime manifest.
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src/ ./src/
COPY benchmarks/ ./benchmarks/
COPY evals/ ./evals/
COPY ee/ ./ee/
COPY srv/ ./srv/

FROM base AS test
COPY tests/ ./tests/
# db/ + web/ sources are part of the contract surface verified by tests
COPY db/ ./db/
COPY web/ ./web/
# governance docs are part of the contract surface verified by tests
COPY AGENTS.md CLAUDE.md PROJECT_SPEC.md TASKS.md ./
COPY docs/ ./docs/
RUN pip install --no-cache-dir -e ".[dev]"
CMD ["python3", "-m", "pytest", "tests/", "-q"]

# verify reproduces committed reports byte-for-byte
FROM test AS verify
RUN python3 -m benchmarks.run && python3 -m evals.run && \
    python3 -m pytest tests/ -q

FROM base AS runtime
RUN pip install --no-cache-dir --no-deps -e .
CMD ["python3", "-c", "import src.core; print('subvocal: ready')"]
