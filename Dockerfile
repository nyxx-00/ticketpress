FROM python:3.13-slim
WORKDIR /app
COPY server.py index.html album.html ./
ENV DATA_DIR=/data PORT=8000 PYTHONUNBUFFERED=1
VOLUME /data
EXPOSE 8000
CMD ["python", "server.py"]
