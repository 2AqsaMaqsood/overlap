FROM python:3.15-slim

WORKDIR /app
COPY server.py cli.py ./
COPY detector ./detector
COPY web ./web
COPY samples ./samples
COPY deploy/serve.py ./deploy/serve.py

RUN useradd --system --no-create-home app
USER app

ENV PYTHONDONTWRITEBYTECODE=1
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3)"]
CMD ["python", "deploy/serve.py"]
