FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /code

# Instalamos dependencias primero para aprovechar la cache de capas de Docker.
COPY pyproject.toml ./
RUN mkdir app && touch app/__init__.py && pip install . && rm -rf app

COPY app ./app
COPY alembic ./alembic
COPY alembic.ini ./

# No correr como root dentro del contenedor.
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000

# El servidor de producción define PORT; en local se usa 8000.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
