# AgentWorks API — Phase 3
# Build:  docker build -t agentworks:phase3 .
# Run:    docker run --rm -p 8000:8000 agentworks:phase3
# Or:     docker compose up --build
# Secrets come from environment variables at run time, never baked into the image.
FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY data ./data
COPY pyproject.toml .

EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
