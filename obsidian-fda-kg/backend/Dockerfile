FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV OBSIDIAN_VAULT_PATH=/app/sample_vault
ENV VECTOR_INDEX_PATH=/app/vector_index

WORKDIR /app/backend

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/app ./app
COPY backend/scripts ./scripts
COPY docker /app/docker
COPY sample_vault /app/sample_vault_seed
RUN chmod +x /app/docker/start-backend.sh \
    && mkdir -p /app/sample_vault /app/vector_index

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).read()"

ENTRYPOINT ["/app/docker/start-backend.sh"]
