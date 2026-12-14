FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /srv/wreport

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app ./app

RUN useradd --create-home --uid 1000 wreport \
    && mkdir -p /srv/wreport/data \
    && chown -R wreport:wreport /srv/wreport
USER wreport

VOLUME ["/srv/wreport/data"]

CMD ["python", "-m", "app.main"]
