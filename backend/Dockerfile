FROM python:3.14.11-slim-trixie AS build
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends build-essential pkg-config default-libmysqlclient-dev \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir uv==0.10.3
COPY . .
RUN uv sync --no-dev --locked --no-editable

FROM python:3.14.11-slim-trixie
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PATH="/app/.venv/bin:$PATH"
RUN apt-get update && apt-get install -y --no-install-recommends libmariadb3 libpango-1.0-0 libpangoft2-1.0-0 fonts-noto-core \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 assessmatrix \
    && useradd --uid 10001 --gid 10001 --no-create-home assessmatrix \
    && install -d -o assessmatrix -g assessmatrix /app/media
COPY --from=build /app/.venv /app/.venv
COPY manage.py ./
USER assessmatrix
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "3", "--threads", "4", "--timeout", "120", "--access-logfile", "-", "config.wsgi:application"]
