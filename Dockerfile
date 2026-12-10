FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HF_HOME=/home/user/.cache/huggingface
RUN useradd -m -u 1000 user
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY ui ./ui
COPY deploy/chroma_db ./chroma_db
COPY start.sh .
RUN sed -i 's/\r$//' start.sh && chmod +x start.sh \
 && mkdir -p /app/logs && chown -R user:user /app

USER user
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('BAAI/bge-small-en-v1.5')"

ENV CHROMA_DIR=/app/chroma_db LOG_DB=/app/logs/requests.db API_URL=http://127.0.0.1:8000
EXPOSE 7860
CMD ["./start.sh"]