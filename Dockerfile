# Situs statis gitgitdev.my.id: dist/ dibangun saat build image, lalu disajikan serve.py (Python standar saja).
FROM python:3.12-alpine
WORKDIR /app
COPY . .
RUN python3 build.py
USER nobody
EXPOSE 8796
CMD ["python3", "serve.py", "--host", "0.0.0.0", "--port", "8796"]
