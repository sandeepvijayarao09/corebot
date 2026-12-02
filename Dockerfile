# Corebot for a team: the Python server plus the claude CLI it calls.
FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends nodejs npm \
 && npm install -g @anthropic-ai/claude-code@2.1.327 \
 && apt-get purge -y npm && apt-get autoremove -y && rm -rf /var/lib/apt/lists/* /root/.npm

RUN useradd --create-home corebot
WORKDIR /app
COPY corebot ./corebot
COPY prompts ./prompts
RUN chmod -R a+rX /app && mkdir data && chown corebot data
USER corebot

ENV COREBOT_BIND=0.0.0.0 PYTHONUNBUFFERED=1
EXPOSE 8787
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8787/health')"
CMD ["python", "-m", "corebot", "serve"]
