# Standalone clean-room backend. The legacy backend image is deliberately separate.
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS build
WORKDIR /app
ENV UV_PYTHON_DOWNLOADS=never
RUN apt-get update && apt-get install -y --no-install-recommends build-essential pkg-config default-libmysqlclient-dev \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir uv==0.10.3
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --no-dev --locked --no-editable

FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PATH="/app/.venv/bin:$PATH" PYTHON_DOTENV_DISABLED=1 XDG_CACHE_HOME=/tmp
RUN apt-get update && apt-get install -y --no-install-recommends libmariadb3 libpango-1.0-0 libpangoft2-1.0-0 libpangocairo-1.0-0 libcairo2 fonts-noto-core \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 assessmatrix \
    && useradd --uid 10001 --gid 10001 --no-create-home assessmatrix
COPY --from=build /app/.venv /app/.venv
# Create report-library generated directories during the build, before runtime becomes non-root/read-only.
RUN python -c "import cairocffi, pangocffi, pangocairocffi"
COPY manage.py ./
COPY academics/ academics/
COPY accounts/ accounts/
COPY assessments/ assessments/
COPY audit/ audit/
COPY config/ config/
COPY core/ core/
COPY insights/ insights/
COPY marking/ marking/
COPY notifications/ notifications/
COPY results/ results/
COPY submissions/ submissions/
USER assessmatrix
EXPOSE 8000
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "3", "--threads", "4", "--timeout", "120", "--access-logfile", "-", "--no-control-socket", "config.wsgi:application"]
