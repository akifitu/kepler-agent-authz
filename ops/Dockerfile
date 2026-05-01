FROM python:3.12-slim

WORKDIR /app
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY pyproject.toml README.md /app/
COPY shared /app/shared
COPY services /app/services
COPY contracts /app/contracts
COPY config /app/config
COPY data/shared-demo-users.yaml /app/data/shared-demo-users.yaml

RUN pip install --no-cache-dir .

EXPOSE 8000 8001 8002 8004 8005
