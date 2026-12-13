FROM python:3.12-slim

WORKDIR /app

# Install uv and curl
RUN apt-get update && apt-get install -y curl && \
    pip install uv && \
    apt-get clean

# Copy dependency files
COPY pyproject.toml uv.lock ./

# Install dependencies
RUN uv sync --frozen

# Copy source code
COPY src/ ./src/
COPY prompts/ ./prompts/

# Expose port
EXPOSE 8001

# Run the application
CMD ["uv", "run", "python", "src/main.py"]
