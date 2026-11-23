# Serviço HTTP do audio2score.  docker build -t audio2score .   ·   docker run -p 8090:8090 audio2score
# Com reconhecimento de letra:  docker build --build-arg LETRA=1 -t audio2score .
FROM python:3.11-slim
ARG LETRA=0
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg build-essential && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml README.md ./
COPY audio2score ./audio2score
RUN pip install --no-cache-dir ".[qualidade]" && if [ "$LETRA" = "1" ]; then pip install --no-cache-dir "faster-whisper>=1,<2" && \
    python -c "from faster_whisper import WhisperModel; WhisperModel('base', device='cpu', compute_type='int8', download_root='/models')"; fi \
 && apt-get purge -y build-essential && apt-get autoremove -y
ENV A2S_HOST=0.0.0.0 A2S_PORT=8090 A2S_MODELS=/models HF_HUB_DISABLE_TELEMETRY=1
RUN useradd -r -u 10001 a2s && mkdir -p /models && chown a2s /models
USER a2s
EXPOSE 8090
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8090/v1/saude')"
CMD ["python", "-m", "audio2score.server"]
