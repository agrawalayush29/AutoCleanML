# ═══════════════════════════════════════════════════════════════
#  AutoCleanML v3 — Dockerfile
# ═══════════════════════════════════════════════════════════════
#
#  Build:
#    docker build -t autocleanml .
#
#  Run CLI:
#    docker run --rm -v $(pwd)/data:/app/data autocleanml \
#      python run.py --input /app/data/myfile.csv --no-ui
#
#  Run Streamlit UI:
#    docker run --rm -p 8501:8501 autocleanml streamlit
#
#  Run FastAPI:
#    docker run --rm -p 8000:8000 autocleanml api
#
# ═══════════════════════════════════════════════════════════════

FROM python:3.11-slim

# Metadata
LABEL maintainer="AutoCleanML"
LABEL version="3.0.0"
LABEL description="Intelligent Automated Data Cleaning Tool"

# System dependencies for scientific Python packages
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    gcc \
    g++ \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy requirements first (Docker layer caching)
COPY requirements.txt requirements_v3.txt* ./

# Install Python dependencies
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt && \
    pip install --no-cache-dir fastapi uvicorn python-multipart && \
    pip install --no-cache-dir streamlit

# Copy entire project
COPY . .

# Create required directories
RUN mkdir -p \
    outputs/cleaned_data \
    outputs/reports \
    outputs/visualizations \
    outputs/pipelines \
    data/feedback \
    data/knowledge_base

# Expose ports
EXPOSE 8501  
# Streamlit
EXPOSE 8000  
# FastAPI

# Environment variables
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV STREAMLIT_SERVER_HEADLESS=true
ENV STREAMLIT_SERVER_PORT=8501
ENV STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

# Smart entrypoint — decide what to run based on CMD
COPY docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh

ENTRYPOINT ["/docker-entrypoint.sh"]
CMD ["streamlit"]
