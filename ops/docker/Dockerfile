# syntax=docker/dockerfile:1

###################
# Build Stage
###################
FROM python:3.11-slim AS builder

# Install uv package manager
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

# Copy dependency files
COPY pyproject.toml uv.lock* ./

# Install dependencies to virtual environment
RUN uv sync --frozen --no-dev

###################
# Runtime Stage
###################
FROM python:3.11-slim

# Install security updates
RUN apt-get update && \
    apt-get upgrade -y && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN useradd -m -u 1000 agent && \
    mkdir -p /app && \
    chown agent:agent /app

WORKDIR /app

# Copy virtual environment from builder
COPY --from=builder --chown=agent:agent /app/.venv /app/.venv

# Copy application code
COPY --chown=agent:agent src /app/src
COPY --chown=agent:agent pyproject.toml /app/

# Set environment
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONPATH="/app/src" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Switch to non-root user
USER agent

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import sys; sys.exit(0)"

# Entrypoint
ENTRYPOINT ["python", "-m", "agent"]
CMD ["check-health"]
