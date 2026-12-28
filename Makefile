# The browser test of the live updates (README.md, Development): the portal's image and Chromium
# (Playwright's image) in Docker Compose; the project removed afterwards (also when stopped) with
# its volume and the image it built. PROJECT names the Compose project: by default one of the
# shell's own, so runs side by side never share containers or the volume.
PROJECT ?= minecraft-portal-browser-$$$$
COMPOSE = docker compose -p $(PROJECT) -f tests/browser/compose.yml

.PHONY: browser-test
browser-test:
	trap '$(COMPOSE) down --volumes --rmi local --timeout 1' EXIT INT TERM; \
	$(COMPOSE) up --build --abort-on-container-exit --exit-code-from browser
