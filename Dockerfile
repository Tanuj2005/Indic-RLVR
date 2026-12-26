FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir uv
COPY src/ src/
COPY pyproject.toml README.md LICENSE uv.lock ./
RUN uv sync --locked --extra demo --no-dev --no-editable
ENV PATH="/app/.venv/bin:$PATH"
USER 1000
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn indic_rlvr.server:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log"]
