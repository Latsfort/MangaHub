FROM node:24-bookworm-slim AS ui
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY index.html tsconfig.json ./
COPY src src
RUN npm run build
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.14 /uv /usr/local/bin/
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev && useradd -u 10001 -m manga && mkdir /config /library && chown manga /config /library
COPY *.py ./
COPY --from=ui /app/dist dist
ENV CONFIG=/config LIBRARY=/library
USER manga
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8787/api/health',timeout=3)"
CMD [".venv/bin/uvicorn","main:app","--host","0.0.0.0","--port","8787"]
