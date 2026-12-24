# The portal: Python's standard library alone, so the image is the Python base and the package.
# It runs as a user without a name (25565, the HomeLab role's minecraft_uid; Compose's user:
# overrides it), with a read-only root: nothing is written but to the mounted folders.
FROM docker.io/library/python:3.14.11-alpine@sha256:9d944bbbe74e157fd2489f44c5217fdf29c5edde90a11f1a99626570ae0ce193

# The package into the interpreter's own site-packages (python -I ignores the working directory
# and PYTHONPATH), compiled here, as the root file system is read-only at run time.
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
      org.opencontainers.image.description="The web portal of a family's Minecraft server: modpack page and sign-up" \
      org.opencontainers.image.licenses="MIT"
