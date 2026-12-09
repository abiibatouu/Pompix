FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir streamlit>=1.40 duckdb>=1.3 pandas>=2.2 pyarrow>=15
EXPOSE 8501
CMD ["streamlit", "run", "explore.py", "--server.address=0.0.0.0", "--server.port=8501"]
