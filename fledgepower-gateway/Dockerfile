# FledgePOWER Gateway Dockerfile
# Based on simplified Fledge-like architecture

FROM docker.io/python:3.11-slim

LABEL maintainer="FledgePOWER Playground"
LABEL description="FledgePOWER Gateway - Simplified Fledge Implementation"

# Set environment variables
ENV FLEDGE_ROOT=/usr/local/fledge
ENV PYTHONUNBUFFERED=1

# Install system dependencies
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    make \
    cmake \
    sqlite3 \
    libsqlite3-dev \
    postgresql-client \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create fledge directories
RUN mkdir -p ${FLEDGE_ROOT}/data \
    ${FLEDGE_ROOT}/plugins/south \
    ${FLEDGE_ROOT}/plugins/north \
    ${FLEDGE_ROOT}/plugins/filter \
    ${FLEDGE_ROOT}/config

WORKDIR ${FLEDGE_ROOT}

# Install Python dependencies for simplified Fledge
RUN pip install --no-cache-dir \
    paho-mqtt \
    pytz \
    requests \
    flask

# Copy custom South Plugin (IEC 61850)
COPY plugins/south/iec61850 ${FLEDGE_ROOT}/plugins/south/iec61850

# Copy configuration files
COPY config/*.json ${FLEDGE_ROOT}/config/

# Copy Web UI
COPY web_ui ${FLEDGE_ROOT}/web_ui

# Copy gateway application
COPY gateway_app.py ${FLEDGE_ROOT}/gateway_app.py

# Create entrypoint script
RUN cat > ${FLEDGE_ROOT}/start.sh <<'EOF'
#!/bin/bash

# Run the integrated gateway application
python3 /usr/local/fledge/gateway_app.py

EOF

# Make script executable
RUN chmod +x ${FLEDGE_ROOT}/start.sh

# Create non-root user
RUN useradd -m -u 1000 fledge && \
    chown -R fledge:fledge ${FLEDGE_ROOT}

# Switch to non-root user
USER fledge

# Expose Fledge GUI port (if needed in future)
EXPOSE 8081

# Environment variables
ENV IED_ADDRESS=ied-simulator
ENV IED_PORT=10102
ENV MQTT_BROKER=mosquitto
ENV MQTT_PORT=1883

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD pgrep -f python || exit 1

# Run the bridge
CMD ["/bin/bash", "/usr/local/fledge/start.sh"]
