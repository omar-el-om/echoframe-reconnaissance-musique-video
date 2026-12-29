# Étape 1 : compiler la partie C++, sans garder le compilateur dans l'image finale.
FROM debian:bookworm-slim AS native
RUN apt-get update && apt-get install -y --no-install-recommends g++ && rm -rf /var/lib/apt/lists/*
COPY native/voting.cpp /src/
RUN g++ -O3 -std=c++17 -Wall -Wextra -Werror -shared -fPIC -o /src/libvoting.so /src/voting.cpp

FROM python:3.13-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /srv/backend
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

# Les dépendances d'abord : cette couche reste en cache tant qu'elles ne changent pas.
COPY pyproject.toml ./
RUN mkdir app && touch app/__init__.py && pip install --no-cache-dir . && rm -rf app build *.egg-info \
    && pip uninstall -y echoframe
COPY . .
COPY --from=native /src/libvoting.so native/libvoting.so

RUN useradd --uid 10001 --create-home echoframe \
    && mkdir -p /data/uploads && chown -R echoframe /data
USER echoframe
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=4s --start-period=20s \
  CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://localhost:8000/ready', timeout=3)"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
