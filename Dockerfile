FROM python:3.12-slim

WORKDIR /app

# Install uv
RUN pip install uv

# Copy dependency files first for better caching
COPY pyproject.toml README.md uv.lock ./

# Install dependencies
RUN uv sync --frozen

# Copy application code
COPY src/ ./src/
COPY templates/ ./templates/
COPY static/ ./static/

# Create uploads directory
RUN mkdir -p static/uploads

# Expose port
EXPOSE 5001

# Run the application
CMD ["uv", "run", "python", "-m", "src.app"]
