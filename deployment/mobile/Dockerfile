FROM python:3.12-slim
RUN pip install --no-cache-dir 'cryptography==46.0.6'
COPY server.py /app/server.py
USER 65532:65532
ENTRYPOINT ["python", "-B", "/app/server.py"]
