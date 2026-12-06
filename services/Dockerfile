FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS build
ARG SERVICE
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv
WORKDIR /build
COPY pyproject.toml uv.lock ./
COPY services ./services
COPY cli ./cli
COPY grader_lib ./grader_lib
RUN uv sync --locked --no-dev --no-editable --package "northwind-${SERVICE}"

FROM python:3.12-slim-bookworm
ARG SERVICE
RUN useradd --system --uid 10001 --home-dir /var/lib/northwind --create-home northwind
COPY --from=build /opt/venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    NW_SERVICE_MODULE=northwind_${SERVICE}.app \
    NW_DATABASE_URL=sqlite:////var/lib/northwind/state.db \
    NW_PORT=8000
USER northwind
EXPOSE 8000
HEALTHCHECK --interval=2s --timeout=2s --start-period=5s --retries=15 \
    CMD ["sh", "-c", "python -c \"import urllib.request; urllib.request.urlopen('http://127.0.0.1:$NW_PORT/health', timeout=2)\""]
CMD ["sh", "-c", "exec uvicorn \"$NW_SERVICE_MODULE:create_app\" --factory --host 0.0.0.0 --port \"$NW_PORT\""]
