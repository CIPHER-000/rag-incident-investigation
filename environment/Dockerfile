FROM ghcr.io/laude-institute/t-bench/python-3-13:20250620

RUN pip install pytest==8.4.2

WORKDIR /app
COPY app/ /app/
RUN if [ -f /app/data.tar ]; then tar -xf /app/data.tar -C /app && rm /app/data.tar; fi \
    && mkdir -p /app/output /app/workspace/current
