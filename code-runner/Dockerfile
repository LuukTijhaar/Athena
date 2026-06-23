FROM python:3.12-slim

# Geen netwerktoegang nodig voor code-runner — alleen lokale executie
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Matplotlib backend zonder display
ENV MPLBACKEND=Agg

COPY executor.py .

# Draai als niet-root gebruiker
RUN adduser --disabled-password --gecos "" runner
USER runner

EXPOSE 8080
CMD ["uvicorn", "executor:app", "--host", "0.0.0.0", "--port", "8080"]
