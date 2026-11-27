FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY computer_vision/requirements.txt /app/computer_vision/requirements.txt
RUN pip install --no-cache-dir -r /app/computer_vision/requirements.txt

COPY computer_vision /app/computer_vision

ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1
ENV YOLO_CONFIG_DIR=/tmp

EXPOSE 8001

CMD ["uvicorn", "computer_vision.services.server:app", "--host", "0.0.0.0", "--port", "8001"]
