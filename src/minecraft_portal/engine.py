"""The built-in Docker backend (SERVER_BACKEND=docker, MODE=engine): the host's servers and control
jobs, done by the portal itself against the Docker Engine API.

Both backends meet the pages at the same interface, the file contracts (README.md): the six modes
write their requests (server-requests/, control/) and read the host's status (servers-status,
control-status) whatever does the work. With the files backend (the default) the host's own jobs
do it; with the docker backend this engine does, one container of its own (the seventh mode), so
the containers people reach never talk to Docker. Inside it, a Runtime does the container work:
DockerRuntime over the Docker API (through a docker-socket-proxy, never the raw socket in this
container), or a fake in the tests.

The engine reads every request as untrusted, as the host's jobs do: its form (lifecycle.valid,
control.read_request), replays (an id seen, created more than a day ago or in the future), the
instance, the person against people.json, the name rules and reserved names, the limits. It keeps
its registry (registry.json in DOCKER_DATA_DIR: the servers, the deleted ones in their grace
period, the requests' outcomes) and each server's world in DOCKER_DATA_DIR/worlds/<instance>/,
which survives the container (a start makes a new one with the settings of the moment: tier,
title, whitelist) and a deletion for the grace period; then it is removed for good.

What it does not do: modpacks, world imports, backups, the players' and settings' controls (their
requests are answered not_allowed), and the host's routing of server addresses: one server runs
at a time on DOCKER_PORT.
"""

from __future__ import annotations

import contextlib
import dataclasses
import http.client
import json
import os
import re
import secrets
import shutil
import sys
import tempfile
import threading
import time
import urllib.parse
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol, cast

from . import control, lifecycle, packs, policy, servers, signup, store
from .config import Config
from .imports import stamp
from .security import read_object

# The labels on every container the engine makes (it never touches another one).
LABEL = "org.minecraft-portal"
# The Docker Engine API's version the requests name (Docker 24 and later).
API = "/v1.43"
DOCKER_SECONDS = 60.0
ANSWER_MAX = 1_000_000
REGISTRY = "registry.json"
CONTAINER_ID = re.compile(r"^[0-9a-f]{64}$")
REGISTRY_MAX = 2_000_000
# How often the engine looks at the requests and the containers; requests' outcomes kept this
# long; a stop's grace for the server to save its world.
TICK_SECONDS = 5.0
KEEP_SECONDS = 2 * 86400
STOP_SECONDS = 60
DAY = 86400
# Requests taken a round at most (of each folder: the rest wait for the next), outcomes kept at most
# (of each kind: the oldest go first), deleted servers kept at once at most (a creation waits).
BATCH = 10
OUTCOMES_MAX = 200
DELETED_MAX = 2
# The container's memory beyond the JVM's heap (MEMORY), and its processes at most.
OVERHEAD = 1.25
PIDS = 1024


class DockerFailed(Exception):
    """A Docker API call that did not do what it should; the message is for the log."""


@dataclasses.dataclass(frozen=True)
class Spec:  # pylint: disable=too-many-instance-attributes  # a container's settings
    """A server's container: its name, image, environment, memory, its world's folder on the
    Docker host, the port it is published on, its network and labels."""

    name: str
    image: str
    env: dict[str, str]
    memory: int
    world: str
    port: int
    network: str
    labels: dict[str, str]


class Runtime(Protocol):
    """What the engine needs of a container runtime."""

    def run(self, spec: Spec) -> None:
        """The server's container made anew (an old one removed) and started; DockerFailed."""
        raise NotImplementedError  # pragma: no cover

    def stop(self, name: str) -> None:
        """The container stopped (its world saved); nothing when there is none; DockerFailed."""
        raise NotImplementedError  # pragma: no cover

    def remove(self, name: str) -> None:
        """The container stopped and removed; nothing when there is none; DockerFailed."""
        raise NotImplementedError  # pragma: no cover

    def state(self, name: str) -> str:
        """The server's state (control.STATES: online, starting, stopped, failed), "stopped" without
        a container; DockerFailed when Docker cannot say."""
        raise NotImplementedError  # pragma: no cover


Send = Callable[[str, str, bytes | None], tuple[int, bytes]]


class DockerRuntime:
    """The Docker Engine API at DOCKER_URL (a docker-socket-proxy's http address), for the engine's
    own containers alone (each named and labelled by it)."""

    def __init__(self, url: str, prefix: str, send: Send | None = None) -> None:
        self.url = urllib.parse.urlsplit(url)
        self.prefix = prefix
        self.send = send or self.http

    def http(self, method: str, path: str, body: bytes | None) -> tuple[int, bytes]:
        """One request to the API: its status and body (at most ANSWER_MAX bytes)."""
        kind = http.client.HTTPSConnection if self.url.scheme == "https" else http.client.HTTPConnection
        connection = kind(self.url.hostname or "", self.url.port, timeout=DOCKER_SECONDS)
        headers = {"Content-Type": "application/json"} if body is not None else {}
        try:
            connection.request(method, API + path, body, headers)
            answer = connection.getresponse()
            return answer.status, answer.read(ANSWER_MAX)
        except (OSError, http.client.HTTPException) as error:
            raise DockerFailed(f"Docker cannot be reached: {type(error).__name__}") from error
        finally:
            connection.close()

    def call(self, method: str, path: str, body: dict[str, Any] | None = None, ok: tuple[int, ...] = ()) -> Any:
        """A call's JSON answer (None without one); DockerFailed for a status not 2xx nor in ok."""
        status, data = self.send(method, path, None if body is None else json.dumps(body).encode())
        if not (200 <= status < 300 or status in ok):
            raise DockerFailed(f"Docker answered {status} to {method} {path.split('?')[0]}")
        try:
            return json.loads(data) if data.strip() else None
        except ValueError:
            return None

    def run(self, spec: Spec) -> None:
        """The container made anew and started (the image pulled first when Docker has none)."""
        self.remove(spec.name)
        body: dict[str, Any] = {
            "Image": spec.image,
            "Env": [f"{key}={value}" for key, value in sorted(spec.env.items())],
            "Labels": spec.labels,
            # The engine's own user (25565 by default), who makes and owns the worlds' folders.
            "User": f"{os.getuid()}:{os.getgid()}",
            "ExposedPorts": {"25565/tcp": {}},
            "HostConfig": {
                "Binds": [f"{spec.world}:/data"],
                "Memory": spec.memory,
                "MemorySwap": spec.memory,
                "PidsLimit": PIDS,
                "CapDrop": ["ALL"],
                "SecurityOpt": ["no-new-privileges:true"],
                "PortBindings": {"25565/tcp": [{"HostPort": str(spec.port)}]},
                "RestartPolicy": {"Name": "no"},
                "NetworkMode": spec.network or "bridge",
            },
        }
        path = f"/containers/create?name={urllib.parse.quote(spec.name)}"
        status, _ = self.send("POST", path, json.dumps(body).encode())
        if status == 404:
            image, tag = image_and_tag(spec.image)
            query = urllib.parse.urlencode({"fromImage": image, "tag": tag})
            self.call("POST", f"/images/create?{query}")
            self.call("POST", path, body)
        elif not 200 <= status < 300:
            raise DockerFailed(f"Docker answered {status} to the creation")
        self.call("POST", f"/containers/{urllib.parse.quote(spec.name)}/start", ok=(304,))

    def stop(self, name: str) -> None:
        """The container stopped (STOP_SECONDS for the server to save), by its id once it is known
        to be the engine's."""
        details = self.inspect(name)
        if details is not None:
            self.call("POST", f"/containers/{details['Id']}/stop?t={STOP_SECONDS}", ok=(304, 404))

    def remove(self, name: str) -> None:
        """The container stopped and removed (its world stays in its folder), by its id once it is
        known to be the engine's."""
        details = self.inspect(name)
        if details is None:
            return
        self.call("POST", f"/containers/{details['Id']}/stop?t={STOP_SECONDS}", ok=(304, 404))
        self.call("DELETE", f"/containers/{details['Id']}?force=true", ok=(404,))

    def inspect(self, name: str) -> dict[str, Any] | None:
        """The container's details when it is one of the engine's, None when there is none."""
        status, data = self.send("GET", f"/containers/{urllib.parse.quote(name)}/json", None)
        if status == 404:
            return None
        try:
            found: Any = json.loads(data) if 200 <= status < 300 else None
        except ValueError:
            found = None
        if not isinstance(found, dict):
            raise DockerFailed(f"Docker answered {status} to the inspection")
        details = cast(dict[str, Any], found)
        labels: Any = cast(dict[str, Any], details.get("Config") or {}).get("Labels") or {}
        server = name.removeprefix(self.prefix)
        mine = isinstance(labels, dict) and cast(dict[str, Any], labels).get(f"{LABEL}.server") == server
        if not mine or not name.startswith(self.prefix) or not CONTAINER_ID.fullmatch(str(details.get("Id", ""))):
            raise DockerFailed(f"a container named {name} is not the engine's")
        return details

    def state(self, name: str) -> str:
        """The server's state by its container: running and healthy (or without a health check)
        online, running and not healthy yet starting, exited with 0 or never started stopped,
        anything else failed."""
        details = self.inspect(name)
        if details is None:
            return "stopped"
        found: Any = details.get("State") or {}
        state = cast(dict[str, Any], found) if isinstance(found, dict) else {}
        status = state.get("Status")
        health: Any = cast(dict[str, Any], state.get("Health") or {}).get("Status")
        if status == "running":
            return {"starting": "starting", "unhealthy": "failed"}.get(str(health), "online")
        if status == "restarting":
            return "starting"
        if status in ("created", "paused") or (status == "exited" and state.get("ExitCode") == 0):
            return "stopped"
        return "failed"


@dataclasses.dataclass(frozen=True)
class Outcome:
    """A request's outcome: its state (done, failed) and message key."""

    state: str
    message: str


class Engine:  # pylint: disable=too-many-public-methods  # a method per job and check
    """The host's servers and control jobs against a Runtime (README.md, Docker backend)."""

    def __init__(self, config: Config, runtime: Runtime, clock: Callable[[], float] = time.time) -> None:
        self.config = config
        self.runtime = runtime
        self.clock = clock
        self.data = config.docker_data_dir
        # Who may do what (policy.py, the policy snapshot of POLICY_FILE): the portal's own rules.
        self.policy = policy.Policy(config.policy_file)
        self.last_tick = 0.0
        self.stopping = threading.Event()

    # The registry.

    def load(self) -> dict[str, Any]:
        """The registry (an empty one before the first server); Unreadable when it is broken."""
        found = read_object(self.data / REGISTRY, REGISTRY_MAX)
        if found is None and (self.data / REGISTRY).exists():
            raise signup.Unreadable(f"{self.data / REGISTRY} is not as it should be")
        registry: dict[str, Any] = found or {}
        for key in ("servers", "deleted", "requests", "control"):
            if not isinstance(registry.get(key), dict):
                registry[key] = {}
        return registry

    def save(self, registry: dict[str, Any]) -> None:
        """The registry written whole (beside it first, then renamed)."""
        write_whole(self.data / REGISTRY, {"v": 1, **registry})

    # One round.

    def tick(self) -> None:
        """One round: the lifecycle requests, the control requests (at most BATCH of each, each
        outcome saved at once), the purge of deleted servers past their grace, the containers'
        states, then the status files."""
        now = self.clock()
        with packs.locked(self.data):
            registry = self.load()
            people = servers.read_people(self.config.people_file)
            folder = self.config.server_requests_dir
            for request in [r for r in lifecycle.list_requests(folder) if r["id"] not in registry["requests"]][:BATCH]:
                outcome = self.lifecycle(registry, request, people, now)
                registry["requests"][str(request["id"])] = {
                    "action": request["action"],
                    "server": request.get("server", ""),
                    "by": request["by"],
                    "state": outcome.state,
                    "message": outcome.message,
                    "updated": stamp(now),
                }
                self.save(registry)
            states = self.states(registry)
            folder = self.config.control_dir
            for request in [r for r in control.list_requests(folder) if r["id"] not in registry["control"]][:BATCH]:
                outcome = self.control(registry, request, states, people, now)
                registry["control"][str(request["id"])] = {
                    "server": str(request.get("server", servers.MAIN)),
                    "action": request["action"],
                    "by": str(request["by"])[:64],
                    "created": request["created"],
                    "state": outcome.state,
                    "message": outcome.message,
                    "updated": stamp(now),
                }
                self.save(registry)
            self.purge(registry, now)
            self.forget(registry, now)
            self.save(registry)
            self.report(registry, self.states(registry), now)
        self.last_tick = now

    def run_forever(self) -> None:
        """Rounds every TICK_SECONDS until stopping is set; a round that fails is described on
        stderr and the next one tries again."""
        while not self.stopping.is_set():
            try:
                self.tick()
            except Exception as error:  # pylint: disable=broad-exception-caught  # the loop goes on
                print(f"engine: {type(error).__name__}: {error}", file=sys.stderr, flush=True)
            self.stopping.wait(TICK_SECONDS)

    def healthy(self) -> bool:
        """Whether a round ended lately (within three rounds and a stop)."""
        return self.clock() - self.last_tick < 3 * TICK_SECONDS + STOP_SECONDS

    def states(self, registry: dict[str, Any]) -> dict[str, str]:
        """Each server's state by its container ("" when Docker cannot say)."""
        found: dict[str, str] = {}
        for server_id in registry["servers"]:
            try:
                found[server_id] = self.runtime.state(self.name(server_id))
            except DockerFailed as error:
                print(f"engine: {server_id}: {error}", file=sys.stderr, flush=True)
                found[server_id] = ""
        return found

    # The lifecycle requests.

    def lifecycle(  # pylint: disable=too-many-return-statements  # one per check
        self, registry: dict[str, Any], request: dict[str, Any], people: dict[str, servers.Person] | None, now: float
    ) -> Outcome:
        """A lifecycle request done, or why not (servers.LIFECYCLE_MESSAGES)."""
        created = control.parse_time(str(request["created"]))
        if not now - DAY <= created <= now + 60:
            return Outcome("failed", "replayed")
        if people is None:
            # The engine has no other word on who is who: without people.json it does nothing.
            return Outcome("failed", "not_allowed")
        action, by = str(request["action"]), str(request["by"])
        entries: dict[str, Any] = registry["servers"]
        entry = cast(dict[str, Any] | None, entries.get(str(request.get("server", ""))))
        person = self.person(people, by)
        steward = self.policy.allowed(person, f"servers.{action}") if action in ("create", "undelete") else False
        if action == "create":
            return self.create(registry, request, steward, now)
        if action == "undelete":
            return self.undelete(registry, request, steward, now)
        if action == "duplicate":
            # No copy of a world here (the engine reports no duplicate: the pages offer none).
            return Outcome("failed", "not_allowed")
        if entry is None:
            return Outcome("failed", "not_found")
        if request.get("instance") != entry.get("instance"):
            return Outcome("failed", "stale_instance")
        scope = self.scope(str(request.get("server", "")), entry)
        if action in ("grant", "revoke"):
            permitted = self.policy.may_grant(person, policy.MANAGER, scope)
        else:
            permitted = self.policy.allowed(person, f"server.{action}", scope)
        if not permitted:
            return Outcome("failed", "not_allowed")
        if action == "delete":
            return self.delete(registry, str(request["server"]), now)
        return self.change(entry, request, people)

    def change(
        self, entry: dict[str, Any], request: dict[str, Any], people: dict[str, servers.Person] | None
    ) -> Outcome:
        """A server's grant, revocation, transfer, tier or title (checked before: who, the instance)."""
        action, person = str(request["action"]), str(request.get("person", ""))
        managers = cast(list[str], entry.get("managers", []))
        if action == "grant":
            if person in managers or not servers.in_people(people, person, self.config.player_groups):
                return Outcome("failed", "bad_request")
            entry["managers"] = sorted({*managers, person})
        elif action == "revoke":
            entry["managers"] = [name for name in managers if name != person]
        elif action == "transfer":
            if people is not None and not servers.in_people(people, person, self.config.admin_groups):
                return Outcome("failed", "bad_request")
            entry["owner"] = person
        elif action == "tier":
            if request.get("tier") not in self.config.docker_tiers:
                return Outcome("failed", "bad_request")
            entry["tier"] = request["tier"]
        else:
            entry["title"] = request["title"]
        return Outcome("done", "done")

    def taken(self, registry: dict[str, Any]) -> set[str]:
        """The names a new server may not take: the servers', the deleted ones' in their grace."""
        deleted = cast(dict[str, dict[str, Any]], registry["deleted"])
        return {*registry["servers"], *(str(item.get("server", "")) for item in deleted.values())}

    def create(  # pylint: disable=too-many-return-statements  # one per check
        self, registry: dict[str, Any], request: dict[str, Any], steward: bool, now: float
    ) -> Outcome:
        """A new server: its name free and allowed, below the limit and with room on the disk; its
        world's folder made, its container at its first start."""
        if not steward:
            return Outcome("failed", "not_allowed")
        name = str(request["server"])
        problem = lifecycle.name_problem(name, self.taken(registry), self.config.reserved_servers)
        if problem:
            return Outcome("failed", problem)
        if len(registry["servers"]) >= self.config.docker_max_servers:
            return Outcome("failed", "limit_existing")
        if len(registry["deleted"]) >= DELETED_MAX:
            return Outcome("failed", "limit_grace")
        if free_bytes(self.data) < self.config.docker_create_needs:
            return Outcome("failed", "no_space")
        if request["tier"] not in self.config.docker_tiers:
            return Outcome("failed", "bad_request")
        instance = secrets.token_hex(16)
        self.world(instance).mkdir(mode=0o750, parents=True)
        for folder in (self.config.requests_dir, self.config.decisions_dir):
            (folder / name).mkdir(mode=0o750, exist_ok=True)
        registry["servers"][name] = {
            "instance": instance,
            "title": request["title"],
            "tier": request["tier"],
            "owner": request["by"],
            "managers": [],
            "created": stamp(now),
        }
        return Outcome("done", "done")

    def delete(self, registry: dict[str, Any], name: str, now: float) -> Outcome:
        """A server deleted: its container removed, its world kept for the grace period."""
        try:
            self.runtime.remove(self.name(name))
        except DockerFailed as error:
            print(f"engine: {name}: {error}", file=sys.stderr, flush=True)
            return Outcome("failed", "error")
        entry = cast(dict[str, Any], registry["servers"].pop(name))
        purge = now + self.config.docker_grace_days * DAY
        registry["deleted"][entry["instance"]] = {
            **entry,
            "server": name,
            "deleted": stamp(now),
            "purge_after": stamp(purge),
        }
        return Outcome("done", "done")

    def undelete(self, registry: dict[str, Any], request: dict[str, Any], steward: bool, now: float) -> Outcome:
        """A deleted server back, in its grace period, while no server has its name, below the limit."""
        if not steward:
            return Outcome("failed", "not_allowed")
        found = cast(dict[str, Any] | None, registry["deleted"].get(str(request["instance"])))
        if found is None or found.get("server") != request["server"]:
            return Outcome("failed", "not_found")
        if control.parse_time(str(found.get("purge_after", ""))) <= now:
            return Outcome("failed", "grace_over")
        if request["server"] in registry["servers"]:
            return Outcome("failed", "name_taken")
        if len(registry["servers"]) >= self.config.docker_max_servers:
            return Outcome("failed", "limit_existing")
        entry = {key: value for key, value in found.items() if key not in ("server", "deleted", "purge_after")}
        registry["servers"][str(request["server"])] = entry | {"instance": request["instance"]}
        del registry["deleted"][str(request["instance"])]
        return Outcome("done", "done")

    def purge(self, registry: dict[str, Any], now: float) -> None:
        """The deleted servers past their grace period gone for good, with their worlds."""
        for instance, found in list(cast(dict[str, dict[str, Any]], registry["deleted"]).items()):
            if control.parse_time(str(found.get("purge_after", ""))) > now:
                continue
            if servers.INSTANCE.fullmatch(instance):
                try:
                    shutil.rmtree(self.world(instance))
                except FileNotFoundError:
                    pass
                except OSError as error:
                    # Kept, and tried again next round.
                    print(f"engine: the world {instance} cannot be removed: {error}", file=sys.stderr, flush=True)
                    continue
            del registry["deleted"][instance]

    def forget(self, registry: dict[str, Any], now: float) -> None:
        """The outcomes older than KEEP_SECONDS forgotten, and their request files removed (the
        host's part of the contract: a finished request's file goes a day after)."""
        for key, folder in (("requests", self.config.server_requests_dir), ("control", self.config.control_dir)):
            kept = cast(dict[str, dict[str, Any]], registry[key])
            for request_id, found in list(kept.items()):
                age = now - control.parse_time(str(found.get("updated", "")))
                if age > DAY and control.ID.fullmatch(request_id):
                    with contextlib.suppress(OSError):
                        os.unlink(folder / f"{request_id}.json")
                if age > KEEP_SECONDS:
                    del kept[request_id]
            # Beyond OUTCOMES_MAX the oldest go, each with its file: an outcome forgotten while its
            # file stays would have the request done again (and counted as waiting by the pages).
            for request_id in sorted(kept)[:-OUTCOMES_MAX]:
                if control.ID.fullmatch(request_id):
                    try:
                        os.unlink(folder / f"{request_id}.json")
                    except FileNotFoundError:
                        pass
                    except OSError:
                        continue
                del kept[request_id]

    # The control requests.

    def control(  # pylint: disable=too-many-arguments,too-many-positional-arguments,too-many-return-statements,too-many-locals
        self,
        registry: dict[str, Any],
        request: dict[str, Any],
        states: dict[str, str],
        people: dict[str, servers.Person] | None,
        now: float,
    ) -> Outcome:
        """A start, stop or restart done, or why not (control.MESSAGES); the other controls are not
        the engine's (not_allowed)."""
        created = control.parse_time(str(request["created"]))
        if not now - DAY <= created <= now + 60:
            return Outcome("failed", "bad_request")
        name, action = str(request.get("server", servers.MAIN)), str(request["action"])
        entry = cast(dict[str, Any] | None, registry["servers"].get(name))
        if entry is None or request.get("instance") != entry.get("instance"):
            return Outcome("failed", "stale_instance")
        if action not in ("start", "stop", "restart"):
            return Outcome("failed", "not_allowed")
        if not self.may(people, str(request["by"]), name, entry, action):
            return Outcome("failed", "not_allowed")
        running = [server for server, state in states.items() if state in ("online", "starting")]
        try:
            if action == "stop":
                self.runtime.stop(self.name(name))
                states[name] = "stopped"
                return Outcome("done", "done")
            if action == "start" and name in running:
                return Outcome("failed", "already_running")
            others = [server for server in running if server != name]
            if others:
                replace: Any = request.get("replace")
                wanted = cast(dict[str, Any], replace) if isinstance(replace, dict) else {}
                other = cast(dict[str, Any], registry["servers"][others[0]])
                if (wanted.get("server"), wanted.get("instance")) != (others[0], other.get("instance")):
                    return Outcome("failed", "other_running")
                if not self.may(people, str(request["by"]), others[0], other, "stop"):
                    return Outcome("failed", "replace_refused")
                self.runtime.stop(self.name(others[0]))
                states[others[0]] = "stopped"
            self.runtime.run(self.spec(name, entry))
            states[name] = "starting"
        except DockerFailed as error:
            print(f"engine: {name}: {error}", file=sys.stderr, flush=True)
            return Outcome("failed", "stop_failed" if action == "stop" else "start_failed")
        return Outcome("done", "done")

    def person(self, people: dict[str, servers.Person] | None, by: str) -> policy.Person:
        """A request's person as the rules see them, by people.json alone (the engine has no
        sign-in): an admin, a player by its groups; their grants by the policy snapshot."""
        if self.config.local_accounts and by.startswith(store.LOCAL_PREFIX):
            # A local account: its grants alone, under the generation the snapshot names now.
            return policy.Person(by, local=True, subject=self.policy.local_subject(by) or "-")
        groups = (people or {}).get(by, servers.Person()).groups
        player = bool(groups & self.config.player_groups)
        return policy.Person(by, admin=bool(groups & self.config.admin_groups), player=player, host_player=player)

    @staticmethod
    def scope(name: str, entry: dict[str, Any]) -> servers.Server:
        """A registry entry as the rules read a server (the engine's are all self-service)."""
        managers = tuple(str(item) for item in cast(list[Any], entry.get("managers", [])))
        return servers.Server(name, str(entry.get("instance", "")), managers=managers)

    def may(  # pylint: disable=too-many-arguments,too-many-positional-arguments  # a control's parts
        self, people: dict[str, servers.Person] | None, by: str, name: str, entry: dict[str, Any], action: str
    ) -> bool:
        """Whether the rules let the person do a control on the server (the engine's own check of the
        control mode's, policy.Policy.allowed): a start, a stop or restart (a replacement's stop too).
        Without people.json, nobody. The control mode's finer rules (the whitelist, the empty
        server's replacement by anyone) are its own."""
        if people is None:
            return False
        return self.policy.allowed(self.person(people, by), f"server.{action}", self.scope(name, entry))

    def spec(self, name: str, entry: dict[str, Any]) -> Spec:
        """A server's container as it is to be now: its tier's memory, its title, its whitelist (the
        names approved on its sign-up page)."""
        memory = self.config.docker_tiers.get(str(entry.get("tier")), min(self.config.docker_tiers.values()))
        instance = str(entry["instance"])
        env = {
            "EULA": "TRUE",
            "TYPE": self.config.docker_server_type,
            "MEMORY": f"{memory}M",
            "MOTD": str(entry.get("title", name)),
            "ENABLE_WHITELIST": "TRUE",
            "ENFORCE_WHITELIST": "TRUE",
            "WHITELIST": ",".join(self.whitelist(name, instance)),
            "ENABLE_AUTOSTOP": "TRUE",
            "AUTOSTOP_TIMEOUT_EST": str(self.config.docker_sleep_minutes * 60),
            "AUTOSTOP_TIMEOUT_INIT": str(self.config.docker_sleep_minutes * 60),
        }
        return Spec(
            name=self.name(name),
            image=self.config.docker_image,
            env=env,
            memory=int(memory * 1024 * 1024 * OVERHEAD),
            world=f"{self.config.docker_host_data_dir}/worlds/{instance}",
            port=self.config.docker_port,
            network=self.config.docker_network,
            labels={f"{LABEL}.server": name, f"{LABEL}.instance": instance},
        )

    def whitelist(self, name: str, instance: str) -> list[str]:
        """The names approved on the server's sign-up page (of its instance), and RESERVED on main."""
        try:
            states = signup.request_states(
                signup.read_requests(self.config.requests_dir / name / "requests.json"),
                signup.read_decisions(self.config.decisions_dir / name / "decisions.json"),
            )
        except signup.Unreadable as error:
            print(f"engine: {name}: the sign-ups cannot be read: {error}", file=sys.stderr, flush=True)
            states = []
        names = {
            str(state["name"])
            for state in states
            if state["status"] == "approved" and state.get("instance", instance) == instance
        }
        if name == servers.MAIN:
            names |= set(self.config.reserved)
        return sorted(names, key=str.casefold)

    # The status files.

    def report(self, registry: dict[str, Any], states: dict[str, str], now: float) -> None:
        """servers-status and control-status as the file contracts have them."""
        entries = cast(dict[str, dict[str, Any]], registry["servers"])
        running = next((server for server, state in states.items() if state in ("online", "starting")), "")
        listed: dict[str, Any] = {
            name: {
                "instance": entry["instance"],
                "title": entry.get("title", name),
                "kind": "panel",
                "state": "active",
                "tier": entry.get("tier", ""),
                "owner": entry.get("owner", ""),
                "managers": entry.get("managers", []),
                "stale_grants": [],
            }
            for name, entry in entries.items()
        }
        free = free_bytes(self.data)
        # The heap (DOCKER_TIERS), as the host's contract writes a tier's memory.
        tiers: dict[str, Any] = {tier: {"heap": f"{mb}M"} for tier, mb in self.config.docker_tiers.items()}
        status: dict[str, Any] = {
            "v": servers.VERSION,
            "updated": stamp(now),
            "limits": {
                "max_existing": self.config.docker_max_servers,
                "existing": len(entries),
                "grace_days": self.config.docker_grace_days,
                "tiers": tiers,
                "free_bytes": free,
                "create_needs_bytes": self.config.docker_create_needs,
            },
            "running": {"server": running, "instance": entries[running]["instance"]} if running else None,
            "servers": listed,
            "deleted": {
                instance: {key: found.get(key) for key in ("server", "deleted", "purge_after")}
                for instance, found in cast(dict[str, dict[str, Any]], registry["deleted"]).items()
            },
            "requests": registry["requests"],
        }
        write_whole(self.config.servers_status_file, status)
        per_server: dict[str, Any] = {}
        for name, entry in entries.items():
            requests = {
                request_id: {key: found[key] for key in ("action", "by", "created", "state", "message", "updated")}
                for request_id, found in cast(dict[str, dict[str, Any]], registry["control"]).items()
                if found.get("server") == name
            }
            per_server[name] = {
                "instance": entry["instance"],
                "server": {
                    "state": states.get(name) or "failed",
                    "players": [],
                    "sleep_minutes": self.config.docker_sleep_minutes,
                    "updated": stamp(now),
                },
                "requests": requests,
            }
        write_whole(self.config.control_status_file, {"servers": per_server})

    def name(self, server: str) -> str:
        """A server's container's name."""
        return f"{self.config.docker_prefix}{server}"

    def world(self, instance: str) -> Path:
        """A server's world's folder (by its instance: a new server under an old name has its own)."""
        return self.data / "worlds" / instance


def image_and_tag(image: str) -> tuple[str, str]:
    """An image's name and tag (latest without one; a registry's port is no tag)."""
    name, _, tag = image.rpartition(":")
    if not name or "/" in tag:
        return image, "latest"
    return name, tag


def free_bytes(folder: Path) -> int:
    """The space left on the folder's disk."""
    info = os.statvfs(folder)
    return info.f_bavail * info.f_frsize


def write_whole(path: Path, data: dict[str, Any]) -> None:
    """A JSON file written beside its place and renamed over it (readers see it whole), 0644."""
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=1)
            file.flush()
            os.fsync(file.fileno())
        os.chmod(name, 0o644)
        os.replace(name, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(name)
        raise
