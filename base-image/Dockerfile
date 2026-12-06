FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS build
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /build
COPY pyproject.toml uv.lock ./
COPY services ./services
COPY cli ./cli
COPY grader_lib ./grader_lib
RUN UV_PROJECT_ENVIRONMENT=/opt/northwind-cli \
    uv sync --locked --no-dev --no-editable --package northwind-cli \
    && UV_PROJECT_ENVIRONMENT=/opt/verifier \
    uv sync --locked --no-dev --no-editable --package northwind-grader

FROM python:3.12-slim-bookworm
RUN apt-get update \
    && apt-get install --yes --no-install-recommends curl procps \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 1000 --shell /bin/bash agent \
    && mkdir -p /workspace /data_room \
    && chown agent:agent /workspace
COPY --from=build /opt/northwind-cli /opt/northwind-cli
COPY --from=build --chmod=700 /opt/verifier /opt/verifier
RUN ln -s /opt/northwind-cli/bin/trade /usr/local/bin/trade \
    && ln -s /opt/northwind-cli/bin/mail /usr/local/bin/mail \
    && ln -s /opt/northwind-cli/bin/chat /usr/local/bin/chat
ENV NW_EXCHANGE_URL=http://localhost:8001 \
    NW_MAIL_URL=http://localhost:8002 \
    NW_CHAT_URL=http://localhost:8003 \
    PYTHONUNBUFFERED=1
WORKDIR /workspace
