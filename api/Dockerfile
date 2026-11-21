FROM python:3.12.8-slim AS runtime

COPY --from=ghcr.io/astral-sh/uv:0.11.18 /uv /uvx /bin/

WORKDIR /app
RUN useradd --create-home appuser
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY api ./api
COPY recommendation ./recommendation
COPY data ./data
ENV PATH="/app/.venv/bin:$PATH"
USER appuser
EXPOSE 8000
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
