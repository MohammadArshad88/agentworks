# AgentWorks API — Phase 4 (deployment-ready, not yet live-deployed)
# Build:  docker build -t agentworks:phase4 .
# Run:    docker run --rm -p 8000:8000 agentworks:phase4
# Or:     docker compose up --build
# Secrets come from environment variables at run time, never baked into the image.
# The image runs as a non-root user. It still has no auth and CORS is
# wide open — see docs/deployment.md before putting it on a public host.
FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN groupadd --system agentworks && useradd --system --gid agentworks agentworks

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY data ./data
COPY pyproject.toml .

RUN chown -R agentworks:agentworks /app
USER agentworks

EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
