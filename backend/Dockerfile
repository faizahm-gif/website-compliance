FROM python:3.12-slim-bookworm
COPY --from=ghcr.io/astral-sh/uv:0.12.7 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never \
    PLAYWRIGHT_BROWSERS_PATH=/browsers HF_HOME=/models PATH=/app/.venv/bin:$PATH
WORKDIR /app

# The packages and the browser change rarely, so they come before the code.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
# Playwright's installer needs libatomic1, and installs the browser's other libraries itself.
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 \
    && playwright install --with-deps --only-shell chromium \
    && rm -rf /var/lib/apt/lists/*

COPY src ./src
RUN uv sync --locked --no-dev

# The browser opens strangers' websites, so it doesn't run as root.
RUN useradd --create-home app && mkdir /models && chown app /models
USER app
CMD ["uvicorn", "--factory", "anupalan.api:create_app", "--host", "0.0.0.0", "--port", "8000", "--timeout-graceful-shutdown", "3"]
