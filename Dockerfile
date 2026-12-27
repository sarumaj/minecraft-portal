# The portal: the Python base, Flask and gunicorn (requirements.txt, pinned and hashed) and the package.
# It runs as a user without a name (25565 by default, the owner the host's folders must have;
# Compose's user: overrides it), with a read-only root: nothing is written but to the mounted folders.
FROM docker.io/library/python:3.14.11-alpine@sha256:9d944bbbe74e157fd2489f44c5217fdf29c5edde90a11f1a99626570ae0ce193

# The dependencies and the package into the interpreter's own site-packages (python -I ignores
# the working directory and PYTHONPATH), compiled here, as the root file system is read-only at
# run time. gunicorn writes only its worker's heartbeat, to /dev/shm (server.py). requirements.txt
# lists every package with its hashes (pip-compile): pip installs exactly those files and nothing else.
COPY requirements.txt /tmp/requirements.txt
RUN python3 -I -m pip install --no-cache-dir --root-user-action=ignore -q --require-hashes --no-deps \
        -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt
COPY src/minecraft_portal /tmp/minecraft_portal
RUN site="$(python3 -I -c 'import sysconfig; print(sysconfig.get_path("purelib"))')" \
    && mv /tmp/minecraft_portal "$site/minecraft_portal" \
    && python3 -I -m compileall -q "$site/minecraft_portal"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

USER 25565:25565
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=10s --retries=3 CMD ["python3", "-I", "-m", "minecraft_portal.health"]
ENTRYPOINT ["python3", "-I", "-m", "minecraft_portal"]

LABEL org.opencontainers.image.title="minecraft-portal" \
      org.opencontainers.image.description="The web portal of a group's Minecraft servers: pages, modpacks, sign-ups, imports and controls" \
      org.opencontainers.image.licenses="MIT"
