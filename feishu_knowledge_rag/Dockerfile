FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY . /app/feishu_knowledge_rag

EXPOSE 8501

CMD ["streamlit", "run", "/app/feishu_knowledge_rag/app.py", "--server.address=0.0.0.0", "--server.port=8501"]
