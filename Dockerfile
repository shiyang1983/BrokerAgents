# Broker Agents Backend Dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy source code
COPY pyproject.toml .
COPY src/ ./src/

# Install dependencies directly (not in editable mode)
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir \
    fastapi>=0.109.0 \
    uvicorn[standard]>=0.27.0 \
    websockets>=12.0 \
    yfinance>=0.2.36 \
    finnhub-python>=2.4.19 \
    sqlalchemy[asyncio]>=2.0.25 \
    aiosqlite>=0.19.0 \
    pandas>=2.2.0 \
    numpy>=1.26.0 \
    pandas-ta>=0.3.14b0 \
    httpx>=0.26.0 \
    apscheduler>=3.10.4 \
    pydantic>=2.6.0 \
    pydantic-settings>=2.1.0 \
    python-dotenv>=1.0.0 \
    structlog>=24.1.0

# Create data directory
RUN mkdir -p /app/data

# Set environment variables
ENV PYTHONPATH=/app/src
ENV HOST=0.0.0.0
ENV PORT=8000

# Expose port
EXPOSE 8000

# Run the application
CMD ["python", "-m", "broker_agents.main"]
