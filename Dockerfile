FROM python:3.11-slim

ARG HTTP_PROXY
ARG HTTPS_PROXY
ARG http_proxy
ARG https_proxy
ARG NO_PROXY
ARG no_proxy

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple \
    PIP_DEFAULT_TIMEOUT=300 \
    PIP_RETRIES=10 \
    HTTP_PROXY=$HTTP_PROXY \
    HTTPS_PROXY=$HTTPS_PROXY \
    http_proxy=$http_proxy \
    https_proxy=$https_proxy \
    NO_PROXY=$NO_PROXY \
    no_proxy=$no_proxy

WORKDIR /app

COPY requirements.txt .
RUN pip install --upgrade pip
RUN pip install torch==2.6.0+cpu \
    --index-url https://download.pytorch.org/whl/cpu \
    --extra-index-url https://mirrors.aliyun.com/pypi/simple \
    --timeout 300 \
    --retries 10
RUN pip install -r requirements.txt --timeout 300 --retries 10

COPY api ./api
COPY ingestion ./ingestion
COPY prompts ./prompts
COPY storage ./storage
COPY main.py ./main.py
COPY mcp_server.py ./mcp_server.py

RUN mkdir -p /app/data /app/docs /app/model_cache

ENV DB_PATH=/app/data/kb.db \
    DOCS_DIR=/app/docs \
    TRANSFORMERS_CACHE=/app/model_cache \
    HF_HOME=/app/model_cache \
    HF_ENDPOINT=https://hf-mirror.com

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
