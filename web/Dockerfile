# Imagem de produção do web (Django). Funciona em ARM (Mac M3) e x86 (Render):
# docker buildx build --platform linux/amd64,linux/arm64 -t ouvidoria-web web
FROM node:22-alpine AS css
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY assets ./assets
COPY templates ./templates
COPY nucleo ./nucleo
RUN npm run css

FROM python:3.12-slim AS run
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY . .
COPY --from=css /app/static/css/app.css ./static/css/app.css
ENV PATH="/app/.venv/bin:$PATH"
RUN DEBUG=1 python manage.py collectstatic --noinput -v0
RUN useradd -m app && chown -R app /app
USER app
EXPOSE 8000
CMD ["sh", "-c", "python manage.py migrate --noinput && gunicorn config.wsgi --bind 0.0.0.0:${PORT:-8000} --workers 3 --access-logfile -"]
