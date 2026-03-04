# IED Simulator Dockerfile
FROM docker.io/python:3.11-slim

LABEL maintainer="FledgePOWER Playground"
LABEL description="IEC 61850 IED Simulator"

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY src/ ./src/
COPY config/ ./config/

# Create non-root user
RUN useradd -m -u 1000 ied && \
    chown -R ied:ied /app

# Switch to non-root user
USER ied

# Expose IEC 61850 MMS port (using 10102 for rootless compatibility)
EXPOSE 10102

# Environment variables (can be overridden)
ENV IED_NAME=SUBSTATION_01
ENV SERVER_HOST=0.0.0.0
ENV SERVER_PORT=10102
ENV UPDATE_INTERVAL=1.0

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import socket; s=socket.socket(); s.connect(('localhost',${SERVER_PORT})); s.close()" || exit 1

# Run the simulator
CMD ["python", "-u", "src/main.py"]
