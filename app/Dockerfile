FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv/app

COPY app/requirements.txt /srv/app/requirements.txt
RUN pip install --no-cache-dir -r /srv/app/requirements.txt

COPY app/ /srv/app/
COPY corpus/ /srv/corpus/
COPY eval/ /srv/eval/
COPY scripts/ /srv/scripts/
COPY tests/ /srv/tests/

RUN useradd --create-home --uid 1000 rag && mkdir -p /srv/logs /srv/eval/results && chown -R rag /srv
USER rag
EXPOSE 8000
