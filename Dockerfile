# -------------------------------------------------------------------
# Springer Capital – Data Engineering Take-Home
# Final Dockerfile
# -------------------------------------------------------------------

# Use official lightweight Python image
FROM python:3.11-slim

# Prevent Python from writing pyc files + ensure unbuffered logs
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Set working directory
WORKDIR /app

# Install system dependencies (if needed for pandas datetime/tz)
RUN apt-get update && apt-get install -y --no-install-recommends \
    tzdata \
 && rm -rf /var/lib/apt/lists/*

# Copy requirement file and install deps
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy project code & data
COPY src ./src
COPY data ./data

# Pre-create folders (will also be volume-mounted)
RUN mkdir -p output profiling

# Default command: run the pipeline
CMD ["python", "src/data_pipeline.py"]
