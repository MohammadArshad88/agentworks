# AgentWorks API — Phase 1
# Build:  docker build -t agentworks:phase1 .
# Run:    docker run --rm -p 8000:8000 agentworks:phase1
# Secrets come from environment variables at run time, never baked into the image.
FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY pyproject.toml .

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
