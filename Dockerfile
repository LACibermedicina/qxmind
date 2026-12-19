# QXMind em contêiner: Python + ffmpeg + OpenCV + NumPy já instalados, usuário sem privilégios, dados em /data.
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && pip install opencv-python-headless numpy
RUN useradd --system --create-home --home-dir /app --shell /usr/sbin/nologin qxmind && mkdir /data && chown qxmind:qxmind /data
WORKDIR /app
COPY --chown=qxmind:qxmind . /app
USER qxmind
VOLUME /data
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys;sys.exit(0 if b'\"ok\": true' in urllib.request.urlopen('http://127.0.0.1:8080/api/health',timeout=4).read() else 1)"
# Escute em 0.0.0.0 só dentro do contêiner; publique a porta atrás de um proxy com HTTPS.
CMD ["python", "vsi_server.py", "--host", "0.0.0.0", "--port", "8080", "--data", "/data"]
