# Сервис: стандартная библиотека, без сборки зависимостей.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    REGISTRY_DB=/app/data/registry.db \
    TENANTS_DIR=/app/data/tenants

WORKDIR /app
COPY src ./src
COPY docs ./docs
COPY tests ./tests
COPY scripts ./scripts

RUN mkdir -p /app/data/tenants && useradd -m service && chown -R service /app
USER service

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8080/health')"

ENTRYPOINT ["python", "-m", "src.main"]
CMD ["serve", "--host", "0.0.0.0", "--port", "8080"]
