FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive
ENV DISPLAY=:99
ENV PATH="/venv/bin:$PATH"

RUN apt-get update && apt-get install -y \
    python3 \
    python3-pip \
    python3-venv \
    python3-full \
    xvfb \
    x11vnc \
    novnc \
    python3-websockify \
    wget \
    ca-certificates \
    curl \
    && rm -rf /var/lib/apt/lists/*

RUN python3 -m venv /venv

RUN pip install --no-cache-dir playwright>=1.50.0

RUN playwright install chromium && \
    playwright install-deps chromium

COPY requirements.txt /app/
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY src/ /app/src/
COPY start.sh /start.sh
RUN chmod +x /start.sh

RUN echo '#!/bin/bash\nexec /venv/bin/python -m src.main "$@"' > /usr/local/bin/gpto && \
    chmod +x /usr/local/bin/gpto

WORKDIR /app

EXPOSE 5900 6080 8000

CMD ["/start.sh"]
