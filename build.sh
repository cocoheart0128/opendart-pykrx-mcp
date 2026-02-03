colima start --arch aarch64 --cpu 4 --memory 8 --disk 60
docker stop 78da50a7f056
docker build -t opendart-pykrx-mcp .
docker run -it \
  -p 8501:8501 \
  --env-file .env \
  opendart-pykrx-mcp
