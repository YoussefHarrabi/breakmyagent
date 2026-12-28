# Image for the API, run on Azure Container Apps. See docs/adr/0013.
#
# Render was the documented target and Render's free tier spins a service down
# after inactivity, which for a page whose entire purpose is being clicked from
# a cold email is the wrong failure. Container Apps holds an instance warm when
# asked to, as Cloud Run did before it.

FROM python:3.12-slim

# Bytecode is written at build time rather than on every cold start, and stdout
# is unbuffered so the platform's log tail shows a traceback as it happens rather
# than when the buffer flushes.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Dependencies first, so a code change does not reinstall them. asyncpg and
# numpy ship wheels for this image, so no build toolchain is needed.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Nothing here needs to write to the filesystem, and the one thing that might,
# the local encoder's model cache, is only reached when no hosted
# encoder is configured. Give it a writable home so that fallback degrades rather than crashes.
RUN useradd --create-home --uid 10001 app \
    && chown -R app:app /app
USER app
ENV HOME=/home/app

# Some hosts set PORT. The default keeps `docker run -p 8080:8080` working
# without it. Shell form on purpose: the variable has to expand.
CMD exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8080}
