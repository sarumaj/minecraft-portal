"""The HTTP server: gunicorn, one process with a thread per connection (MAX_CONNECTIONS; the live
mode LIVE_CONNECTIONS and a few; more wait for one), one request per connection, no access log (the
people's names). Nothing is written outside the mounts: the worker's heartbeat file is in /dev/shm (a tmpfs in every
container, also with a read-only root), gunicorn's control socket is off."""

from __future__ import annotations

import threading
from typing import Any

import gunicorn.http.wsgi
from flask import Flask
from gunicorn.app.base import BaseApplication

from .config import Config

# The Server header names the portal alone (gunicorn's own names gunicorn).
setattr(gunicorn.http.wsgi, "SERVER", "minecraft-portal")


# The live mode's threads besides its streams' (LIVE_CONNECTIONS): the health check and a refusal
# (429, 503) still answer while every stream is held.
LIVE_SPARE = 4


def options(config: Config) -> dict[str, Any]:
    """gunicorn's settings for the configuration (the live mode: a thread per stream it holds,
    live.py; its own process, so the streams never take the pages' threads)."""
    threads = config.live_connections + LIVE_SPARE if config.mode == "live" else config.max_connections
    return {
        "bind": [f"0.0.0.0:{config.port}"],
        "workers": 1,
        "worker_class": "gthread",
        # One process: the upload's lock, the connections' and the streams' counts are its own.
        "threads": threads,
        "worker_connections": threads,
        "backlog": 32,
        "keepalive": 0,
        # The worker's heartbeat (gthread's main loop beats while a thread serves a long upload).
        "timeout": 60,
        "graceful_timeout": 10,
        "worker_tmp_dir": "/dev/shm",
        "control_socket_disable": True,
        "accesslog": None,
        "errorlog": "-",
        "loglevel": "warning",
    }


class Server(BaseApplication):  # pylint: disable=abstract-method  # gunicorn's
    """The app under gunicorn, with the settings of options()."""

    def __init__(self, app: Flask, settings: dict[str, Any]) -> None:
        self.app = app
        self.settings = settings
        super().__init__()

    def load_config(self) -> None:
        """The settings, into gunicorn's configuration."""
        for key, value in self.settings.items():
            self.cfg.set(key, value)

    def load(self) -> Any:
        """The WSGI application (in the worker: the docker backend's engine starts its rounds here,
        in the process that serves its health check; view fetches the issuer's keys ahead)."""
        worker = self.app.extensions.get("engine")
        if worker is not None:
            threading.Thread(target=worker.run_forever, name="engine", daemon=True).start()
        # view's sign-in: the issuer's configuration and keys, fetched once ahead.
        warm = self.app.extensions.get("warm")
        if warm is not None:
            threading.Thread(target=warm, name="oidc-warm", daemon=True).start()
        return self.app


def serve(app: Flask, config: Config) -> None:
    """Serves the app on its port until stopped."""
    Server(app, options(config)).run()
