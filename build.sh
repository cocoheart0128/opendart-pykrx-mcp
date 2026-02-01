docker stop dc1ef360d227
docker build -t opendart-pykrx-mcp .
docker run -it \
  -p 8501:8501 \
  --env-file .env \
  opendart-pykrx-mcp
