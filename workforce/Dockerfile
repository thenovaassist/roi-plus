# ROI Workforce worker. Build from the repo root so config/ and tenants/ are included:
#   docker build -f workforce/Dockerfile -t roi-workforce .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 ROI_HOME=/app/tenants ROI_CONFIG_DIR=/app/config
WORKDIR /app

COPY workforce/pyproject.toml workforce/pyproject.toml
COPY workforce/src workforce/src
RUN pip install --no-cache-dir ./workforce

COPY config config
COPY tenants tenants
# Agent prompts and skills: `roi versions seed` loads them into prompt_versions
COPY skills skills
COPY docs/system docs/system

# Run as a non-root user.
RUN useradd --create-home roi && chown -R roi /app
USER roi

# Workers per container. Scale containers for more: docker compose up --scale workforce=3
ENV ROI_WORKERS=4
CMD ["roi", "work"]
