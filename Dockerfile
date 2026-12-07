FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    MODELS_DIR=/models \
    FONTS_DIR=/app/fonts \
    DATA_DIR=/data \
    MUSIC_DIR=/data/music \
    TTS_ENGINE=piper \
    DEFAULT_VOICE=fr_FR-siwis-medium

# FFmpeg, espeak-ng (voix de secours), rclone (envoi vers Google Drive)
RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg espeak-ng curl unzip ca-certificates fontconfig \
    && curl -fsSL https://rclone.org/install.sh | bash \
    && apt-get purge -y unzip && apt-get autoremove -y && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/requirements.txt
RUN pip install -r /app/requirements.txt

# Voix françaises Piper (téléchargées une seule fois, à la construction)
RUN mkdir -p /models \
    && python -m piper_tts.download_voices --download-dir /models fr_FR-siwis-medium \
    && (python -m piper_tts.download_voices --download-dir /models fr_FR-tom-medium || true) \
    && ls -la /models

COPY fonts /app/fonts
RUN mkdir -p /usr/share/fonts/truetype/usine && cp /app/fonts/*.ttf /usr/share/fonts/truetype/usine/ && fc-cache -f
COPY app /app/app
COPY examples /app/examples
COPY Json /app/Json

WORKDIR /app/app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD curl -fs http://localhost:8000/health || exit 1
# "nice" : le rendu passe après n8n/Postiz pour ne pas ralentir le reste du serveur
CMD ["nice", "-n", "10", "uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000"]
