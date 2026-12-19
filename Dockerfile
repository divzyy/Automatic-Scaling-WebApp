
FROM python:3.10-slim

WORKDIR /app

COPY main.py .
COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

EXPOSE 8080

CMD ["python", "-m", "functions_framework", "--target=watermark", "--port=8080"]
