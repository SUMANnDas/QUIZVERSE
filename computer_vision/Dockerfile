FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

ARG INSTALL_YOLO=false
COPY computer_vision/requirements.txt /app/computer_vision/requirements.txt
RUN if [ "$INSTALL_YOLO" = "true" ]; then \
      pip install --no-cache-dir -r /app/computer_vision/requirements.txt; \
    else \
      grep -v '^ultralytics' /app/computer_vision/requirements.txt > /tmp/requirements-no-yolo.txt && \
      pip install --no-cache-dir -r /tmp/requirements-no-yolo.txt; \
    fi

COPY computer_vision /app/computer_vision

ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1
ENV YOLO_CONFIG_DIR=/tmp

EXPOSE 8001

CMD ["uvicorn", "computer_vision.services.server:app", "--host", "0.0.0.0", "--port", "8001"]
