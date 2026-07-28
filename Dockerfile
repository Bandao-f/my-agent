FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PERSONAL_AGENT_KNOWLEDGE_DIR=/app/knowledge \
    PERSONAL_AGENT_WEB_DIR=/app/web

WORKDIR /app

RUN addgroup --system agent && adduser --system --ingroup agent agent

COPY pyproject.toml README.md ./
COPY agent.json ./agent.json
COPY src ./src
COPY knowledge ./knowledge
COPY web ./web

RUN pip install --no-cache-dir . \
    && mkdir -p /app/data \
    && chown agent:agent /app/data

USER agent

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/agent/live', timeout=3)"

CMD ["uvicorn", "personal_agent.app.api.server:app", "--host", "0.0.0.0", "--port", "8000"]
