"""The docker backend's engine (SERVER_BACKEND=docker, MODE=engine): the six modes write their
requests and read the status files exactly as with the host's jobs, and the engine does the work
through a container runtime (a fake here, DockerRuntime's calls checked apart): creation, the
starts with the whitelist and the tier, one server at a time, deletion with its grace period,
undeletion and the purge, the grants and the title, and every refusal the host's jobs make."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import os
import pathlib
from typing import Any

import pytest
from conftest import NOW, PEOPLE, Portal, family, handle, maintainer, make_config, people, text

from minecraft_portal import app as portal
from minecraft_portal import engine
from minecraft_portal.config import MB, Config, ConfigError
from minecraft_portal.imports import stamp

HOST_DATA = "/srv/minecraft/engine"
DAY = 86400


class FakeRuntime:
    """A container runtime that remembers its containers and what it was asked."""

    def __init__(self) -> None:
        self.containers: dict[str, str] = {}
        self.specs: dict[str, engine.Spec] = {}
        self.calls: list[tuple[str, str]] = []
        self.failing = False

    def run(self, spec: engine.Spec) -> None:
        self.calls.append(("run", spec.name))
        if self.failing:
            raise engine.DockerFailed("no")
        self.containers[spec.name], self.specs[spec.name] = "starting", spec

    def stop(self, name: str) -> None:
        self.calls.append(("stop", name))
        if name in self.containers:
            self.containers[name] = "stopped"

    def remove(self, name: str) -> None:
        self.calls.append(("remove", name))
        self.containers.pop(name, None)

    def state(self, name: str) -> str:
        if self.failing:
            raise engine.DockerFailed("no")
        return self.containers.get(name, "stopped")


class Site:
    """The six modes and the engine on the same folders, the engine's clock its own."""

    def __init__(self, site: Portal) -> None:
        self.site = site
        self.now = NOW
        self.runtime = FakeRuntime()
        (site.root / "engine").mkdir()
        self.config = engine_config(site.root)
        self.engine = engine.Engine(self.config, self.runtime, lambda: self.now)
        self.engine.tick()

    def tick(self, later: float = 0) -> None:
        self.now += later
        self.engine.tick()

    def status(self) -> dict[str, Any]:
        return json.loads((self.site.root / "servers-status" / "status.json").read_text())

    def control_status(self, server: str) -> dict[str, Any]:
        found: dict[str, Any] = json.loads((self.site.root / "control-status" / "status.json").read_text())
        return found["servers"][server]

    def instance(self, server: str) -> str:
        return str(self.status()["servers"][server]["instance"])

    def outcomes(self) -> list[tuple[str, str, str]]:
        found = self.status()["requests"]
        return [(item["action"], item["state"], item["message"]) for _, item in sorted(found.items())]

    def post(self, path: str, headers: dict[str, str], server: str, listed: bool = True, **form: str) -> str:
        """A form for the server (its instance the engine's, when listed)."""
        if listed:
            form["instance"] = self.instance(server)
        reply = self.site.post(path, headers, now=self.now, server=server, **form)
        assert reply.status == 303, (reply.status, text(reply))
        return reply.headers["location"]


def engine_config(root: pathlib.Path, **changes: Any) -> Config:
    settings: dict[str, Any] = {
        "server_backend": "docker",
        "docker_url": "http://docker-proxy:2375",
        "docker_data_dir": root / "engine",
        "docker_host_data_dir": HOST_DATA,
        "docker_create_needs": 0,
    }
    return make_config(root, "engine", **(settings | changes))


@pytest.fixture(name="docker")
def fixture_docker(site: Portal) -> Site:
    return Site(site)


def create(docker: Site, name: str, tier: str = "small") -> None:
    location = docker.post("/servers/create", maintainer(), server=name, listed=False, title=name.title(), tier=tier)
    assert location.startswith("/servers?m=create_asked&r=")
    docker.tick()


def test_the_engine_reports_no_server_before_the_first_one(docker: Site) -> None:
    status = docker.status()
    assert status["v"] == 1 and status["servers"] == {} and status["running"] is None
    assert (
        status["limits"]["tiers"] == {"small": {"heap": "2048M"}, "medium": {"heap": "4096M"}}
        and status["limits"]["max_existing"] == 4
    )
    assert "Minecraft" in text(handle(docker.site.view, "GET", "/servers", maintainer()))


def test_a_new_server_is_made_and_listed(docker: Site) -> None:
    create(docker, "survival")
    assert docker.outcomes() == [("create", "done", "done")]
    entry = docker.status()["servers"]["survival"]
    assert (entry["title"], entry["tier"], entry["owner"], entry["kind"]) == ("Survival", "small", "oscar", "panel")
    assert (docker.site.root / "engine" / "worlds" / entry["instance"]).is_dir()
    assert (docker.site.root / "requests" / "survival").is_dir() and (
        docker.site.root / "decisions" / "survival"
    ).is_dir()
    shown = text(handle(docker.site.view, "GET", "/servers", maintainer()))
    assert "Survival" in shown and docker.control_status("survival")["server"]["state"] == "stopped"


def test_a_start_runs_the_container_with_the_whitelist_and_the_tier(docker: Site) -> None:
    create(docker, "survival")
    instance = docker.instance("survival")
    docker.post("/join", family("alice"), server="survival", name="Alice_1", kind="self")
    [state] = docker.site.states("survival")
    docker.post("/join/decide", maintainer(), server="survival", id=state["id"], name="Alice_1", action="approve")
    assert docker.post("/server/start", maintainer(), server="survival").startswith("/s/survival/?m=start_asked&c=")
    docker.tick()
    spec = docker.runtime.specs["mc-survival"]
    assert spec.image == "docker.io/itzg/minecraft-server:stable" and spec.world == f"{HOST_DATA}/worlds/{instance}"
    assert spec.env["WHITELIST"] == "Alice_1" and spec.env["MEMORY"] == "2048M" and spec.env["EULA"] == "TRUE"
    assert spec.env["MOTD"] == "Survival" and spec.memory == int(2048 * 1024 * 1024 * 1.25)
    assert spec.labels == {"org.minecraft-portal.server": "survival", "org.minecraft-portal.instance": instance}
    assert docker.status()["running"] == {"server": "survival", "instance": instance}
    assert docker.control_status("survival")["server"]["state"] == "starting"
    [request] = docker.control_status("survival")["requests"].values()
    assert (request["action"], request["state"]) == ("start", "done")


def test_one_server_runs_at_a_time(docker: Site) -> None:
    create(docker, "survival")
    create(docker, "creative2")
    docker.post("/server/start", maintainer(), server="survival")
    docker.tick()
    docker.runtime.containers["mc-survival"] = "online"
    docker.tick()
    # The portal itself refuses a start without the replacement while another runs.
    assert docker.post("/server/start", maintainer(), server="creative2").endswith("m=other_running")
    location = docker.post(
        "/server/start",
        maintainer(),
        server="creative2",
        replace_server="survival",
        replace_instance=docker.instance("survival"),
    )
    assert "m=replace_asked&c=" in location
    docker.tick()
    assert docker.runtime.containers == {"mc-survival": "stopped", "mc-creative2": "starting"}
    assert docker.status()["running"]["server"] == "creative2"


def test_a_tier_change_applies_at_the_next_start(docker: Site) -> None:
    create(docker, "survival")
    assert "m=tier_asked" in docker.post("/servers/tier", maintainer(), server="survival", tier="medium")
    docker.tick()
    assert docker.status()["servers"]["survival"]["tier"] == "medium"
    docker.post("/server/start", maintainer(), server="survival")
    docker.tick()
    assert docker.runtime.specs["mc-survival"].env["MEMORY"] == "4096M"
    docker.post("/server/stop", maintainer(), server="survival")
    docker.tick()
    assert docker.runtime.containers["mc-survival"] == "stopped"


def test_grants_transfer_and_title(docker: Site) -> None:
    create(docker, "survival")
    docker.post("/servers/grant", maintainer(), server="survival", person="milo")
    docker.tick()
    assert docker.status()["servers"]["survival"]["managers"] == ["milo"]
    docker.post("/servers/title", family("milo"), server="survival", title="Our World")
    docker.tick()
    assert docker.status()["servers"]["survival"]["title"] == "Our World"
    people(docker.site.root, PEOPLE | {"dora": {"groups": ["family", "maintainers"]}})
    docker.post("/servers/transfer", maintainer(), server="survival", person="dora")
    docker.post("/servers/revoke", maintainer(), server="survival", person="milo")
    docker.tick()
    entry = docker.status()["servers"]["survival"]
    assert (entry["owner"], entry["managers"]) == ("dora", [])


def test_a_deleted_server_waits_its_grace_then_is_purged(docker: Site) -> None:
    create(docker, "survival")
    instance = docker.instance("survival")
    world = docker.site.root / "engine" / "worlds" / instance
    docker.post("/server/start", maintainer(), server="survival")
    docker.tick()
    docker.post("/servers/delete", maintainer(), server="survival", confirm="survival")
    docker.tick()
    assert "mc-survival" not in docker.runtime.containers and "survival" not in docker.status()["servers"]
    deleted = docker.status()["deleted"][instance]
    assert deleted["server"] == "survival" and deleted["purge_after"] == stamp(docker.now + 14 * DAY)
    assert world.is_dir()
    # Undeleted in its grace period, with its world.
    docker.post("/servers/undelete", maintainer(), server="survival", listed=False, instance=instance)
    docker.tick()
    assert docker.instance("survival") == instance and docker.status()["deleted"] == {}
    docker.post("/servers/delete", maintainer(), server="survival", confirm="survival")
    docker.tick()
    docker.tick(14 * DAY + 1)
    assert docker.status()["deleted"] == {} and not world.exists()


def lifecycle_file(docker: Site, **fields: Any) -> None:
    """A lifecycle request written as the servers mode would (or a forged one)."""
    request_id = f"20261226T100000Z-{len(list((docker.site.root / 'server-requests').glob('*'))):08x}"
    data = {"v": 1, "id": request_id, "created": stamp(docker.now)} | fields
    (docker.site.root / "server-requests" / f"{request_id}.json").write_text(json.dumps(data))


def test_the_engine_checks_every_request_again(docker: Site) -> None:
    create(docker, "survival")
    instance = docker.instance("survival")
    base = {"action": "create", "title": "X", "tier": "small"}
    lifecycle_file(docker, **base, by="milo", server="nope-one")  # not a maintainer in people.json
    lifecycle_file(docker, **base, by="oscar", server="admin")  # reserved
    lifecycle_file(docker, **base, by="oscar", server="survival")  # taken
    lifecycle_file(docker, **(base | {"tier": "huge"}), by="oscar", server="big-one")  # no such tier
    old = {"action": "tier", "by": "oscar", "server": "survival", "instance": instance, "tier": "medium"}
    lifecycle_file(docker, **old, **{"created": stamp(docker.now - 2 * DAY)})  # replayed
    lifecycle_file(docker, **(old | {"instance": "0" * 32}))  # stale
    lifecycle_file(docker, action="title", by="alice", server="survival", instance=instance, title="Mine")
    docker.tick()
    assert docker.outcomes()[1:] == [
        ("create", "failed", "not_allowed"),
        ("create", "failed", "name_reserved"),
        ("create", "failed", "name_taken"),
        ("create", "failed", "bad_request"),
        ("tier", "failed", "replayed"),
        ("tier", "failed", "stale_instance"),
        ("title", "failed", "not_allowed"),
    ]
    assert docker.status()["servers"]["survival"]["tier"] == "small"


def test_the_engine_duplicates_nothing(docker: Site) -> None:
    create(docker, "survival")
    instance = docker.instance("survival")
    copy = {"server": "survival", "instance": instance, "name": "survival-two", "title": "Mine"}
    lifecycle_file(docker, action="duplicate", by="oscar", **copy)
    docker.tick()
    assert docker.outcomes()[1:] == [("duplicate", "failed", "not_allowed")]
    assert docker.status()["servers"]["survival"]["title"] == "Survival"
    assert "survival-two" not in docker.status()["servers"]


def test_without_people_json_the_engine_does_nothing(docker: Site) -> None:
    create(docker, "survival")
    (docker.site.root / "people" / "people.json").unlink()
    lifecycle_file(docker, action="create", by="oscar", server="second", title="X", tier="small")
    control_file(docker, "survival", "start")
    docker.tick()
    assert docker.outcomes()[-1] == ("create", "failed", "not_allowed")
    [request] = docker.control_status("survival")["requests"].values()
    assert request["message"] == "not_allowed" and not docker.runtime.calls


def test_the_engine_checks_who_controls_a_server(docker: Site) -> None:
    create(docker, "survival")
    create(docker, "second")
    control_file(docker, "survival", "stop", by="alice")  # a player, no manager
    control_file(docker, "survival", "start", by="eve")  # nobody in people.json
    control_file(docker, "survival", "start", by="alice")
    docker.tick()
    messages = [item["message"] for _, item in sorted(docker.control_status("survival")["requests"].items())]
    assert messages == ["not_allowed", "not_allowed", "done"]
    replace = {"server": "survival", "instance": docker.instance("survival")}
    control_file(docker, "second", "start", by="alice", replace=replace)
    docker.tick()
    [request] = docker.control_status("second")["requests"].values()
    assert request["message"] == "replace_refused" and docker.runtime.containers["mc-survival"] == "starting"


def test_deleted_servers_in_their_grace_hold_back_a_creation(docker: Site) -> None:
    for name in ("one-a", "two-b", "three"):
        create(docker, name)
    for name in ("one-a", "two-b"):
        docker.post("/servers/delete", maintainer(), server=name, confirm=name)
    docker.tick()
    lifecycle_file(docker, action="create", by="oscar", server="four", title="X", tier="small")
    docker.tick()
    assert docker.outcomes()[-1] == ("create", "failed", "limit_grace")


def test_a_world_that_cannot_be_removed_is_kept_and_tried_again(docker: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    create(docker, "survival")
    instance = docker.instance("survival")
    docker.post("/servers/delete", maintainer(), server="survival", confirm="survival")
    docker.tick()

    def refuse(_: object) -> None:
        raise PermissionError("no")

    monkeypatch.setattr(engine.shutil, "rmtree", refuse)
    docker.tick(15 * DAY)
    assert instance in docker.status()["deleted"]
    monkeypatch.undo()
    docker.tick()
    assert docker.status()["deleted"] == {}


def test_the_outcomes_kept_are_bounded(docker: Site) -> None:
    registry = docker.engine.load()
    registry["requests"] = {
        f"20261226T100000Z-{index:08x}": {"state": "done", "updated": stamp(docker.now)}
        for index in range(engine.OUTCOMES_MAX + 15)
    }
    docker.engine.forget(registry, docker.now)
    assert len(registry["requests"]) == engine.OUTCOMES_MAX
    assert min(registry["requests"]) == f"20261226T100000Z-{15:08x}"


def test_a_request_whose_outcome_was_forgotten_is_not_done_again(docker: Site) -> None:
    # More than OUTCOMES_MAX requests within a day: the oldest outcome goes, and its file with it;
    # the stop it was must not be done again (and again, every round) on the server running now.
    create(docker, "survival")
    control_file(docker, "survival", "stop")
    for _ in range(engine.OUTCOMES_MAX):
        control_file(docker, "survival", "backup")
    for _ in range(engine.OUTCOMES_MAX // engine.BATCH + 2):
        docker.tick()
    left = sorted(path.stem for path in (docker.site.root / "control").glob("*.json"))
    assert left == sorted(docker.engine.load()["control"]) and len(left) == engine.OUTCOMES_MAX
    docker.runtime.containers["mc-survival"] = "online"
    docker.runtime.calls.clear()
    docker.tick()
    docker.tick()
    assert docker.runtime.calls == [] and docker.runtime.containers["mc-survival"] == "online"
    # A new request is done as before (control_file's ids count the files: one more first).
    (docker.site.root / "control" / ".placeholder").write_text("")
    control_file(docker, "survival", "stop")
    docker.tick()
    assert docker.runtime.calls == [("stop", "mc-survival")]


def test_a_round_takes_a_few_requests_at_a_time(docker: Site) -> None:
    create(docker, "survival")
    for _ in range(engine.BATCH + 3):
        control_file(docker, "survival", "stop")
    docker.tick()
    assert len(docker.control_status("survival")["requests"]) == engine.BATCH
    docker.tick()
    assert len(docker.control_status("survival")["requests"]) == engine.BATCH + 3


def test_the_limit_and_the_disk_stop_a_creation(docker: Site) -> None:
    docker.engine.config = engine_config(docker.site.root, docker_max_servers=1)
    create(docker, "survival")
    lifecycle_file(docker, action="create", by="oscar", server="second", title="X", tier="small")
    docker.tick()
    assert docker.outcomes()[-1] == ("create", "failed", "limit_existing")
    docker.engine.config = engine_config(docker.site.root, docker_create_needs=10**18)
    lifecycle_file(docker, action="create", by="oscar", server="third", title="X", tier="small")
    docker.tick()
    assert docker.outcomes()[-1] == ("create", "failed", "no_space")


def control_file(docker: Site, server: str, action: str, **fields: Any) -> None:
    folder = docker.site.root / "control"
    request_id = f"20261226T100000Z-{len(list(folder.glob('*'))):08x}"
    data = {"id": request_id, "server": server, "instance": docker.instance(server), "action": action, "by": "oscar"}
    data |= {"created": stamp(docker.now)} | fields
    (folder / f"{request_id}.json").write_text(json.dumps(data))


def test_the_engine_does_starts_stops_and_restarts_alone(docker: Site) -> None:
    create(docker, "survival")
    control_file(docker, "survival", "backup")
    control_file(docker, "survival", "start", created=stamp(docker.now - 2 * DAY))
    control_file(docker, "survival", "start", instance="0" * 32)
    docker.tick()
    found = sorted(docker.control_status("survival")["requests"].items())
    assert [(item["action"], item["message"]) for _, item in found] == [
        ("backup", "not_allowed"),
        ("start", "bad_request"),
        ("start", "stale_instance"),
    ]
    control_file(docker, "survival", "start")
    docker.tick()
    control_file(docker, "survival", "start")
    control_file(docker, "survival", "restart")
    docker.tick()
    messages = [item["message"] for _, item in sorted(docker.control_status("survival")["requests"].items())]
    assert messages[-2:] == ["already_running", "done"]
    assert docker.runtime.calls.count(("run", "mc-survival")) == 2


def test_a_runtime_that_fails_is_reported(docker: Site, capsys: pytest.CaptureFixture[str]) -> None:
    create(docker, "survival")
    docker.runtime.failing = True
    control_file(docker, "survival", "start")
    docker.tick()
    [request] = docker.control_status("survival")["requests"].values()
    assert (request["state"], request["message"]) == ("failed", "start_failed")
    assert docker.control_status("survival")["server"]["state"] == "failed"
    assert "engine: survival: no" in capsys.readouterr().err


def test_finished_requests_are_forgotten_and_their_files_removed(docker: Site) -> None:
    create(docker, "survival")
    assert list((docker.site.root / "server-requests").glob("*.json"))
    docker.tick(DAY + 1)
    assert not list((docker.site.root / "server-requests").glob("*.json"))
    assert docker.outcomes()
    docker.tick(DAY)
    assert docker.outcomes() == []


def test_a_broken_registry_stops_the_rounds(docker: Site, capsys: pytest.CaptureFixture[str]) -> None:
    class Once:
        """A stop asked for after the first round."""

        def __init__(self) -> None:
            self.rounds = 0

        def is_set(self) -> bool:
            return self.rounds > 0

        def wait(self, _: float) -> None:
            self.rounds += 1

    (docker.site.root / "engine" / "registry.json").write_text("[")
    setattr(docker.engine, "stopping", Once())
    docker.engine.run_forever()
    assert "engine: Unreadable" in capsys.readouterr().err


def test_the_engines_health_is_its_rounds(site: Portal) -> None:
    (site.root / "engine").mkdir()
    app = portal.create_app(engine_config(site.root))
    worker = app.extensions["engine"]
    assert isinstance(worker, engine.Engine)
    assert handle(app, "GET", "/healthz").status == 503
    worker.runtime = FakeRuntime()
    worker.clock = lambda: NOW
    worker.tick()
    assert handle(app, "GET", "/healthz").status == 200
    assert handle(app, "GET", "/servers", maintainer()).status == 404


# DockerRuntime's calls.


class Docker:  # pylint: disable=too-few-public-methods  # the API, as DockerRuntime sends to it
    """A fake Docker API: the answers by method and path (without the query), and the calls."""

    def __init__(self, answers: dict[tuple[str, str], list[tuple[int, Any]]]) -> None:
        self.answers = answers
        self.calls: list[tuple[str, str, Any]] = []

    def send(self, method: str, path: str, body: bytes | None) -> tuple[int, bytes]:
        self.calls.append((method, path, None if body is None else json.loads(body)))
        queue = self.answers.get((method, path.split("?")[0]), [(204, None)])
        status, data = queue.pop(0) if len(queue) > 1 else queue[0]
        return status, b"" if data is None else json.dumps(data).encode()


CONTAINER = "c" * 64


def mine(state: dict[str, Any], server: str = "survival") -> dict[str, Any]:
    return {"Id": CONTAINER, "Config": {"Labels": {"org.minecraft-portal.server": server}}, "State": state}


SPEC = engine.Spec(
    name="mc-survival",
    image="docker.io/itzg/minecraft-server:stable",
    env={"EULA": "TRUE"},
    memory=2_684_354_560,
    world=f"{HOST_DATA}/worlds/{'a' * 32}",
    port=25565,
    network="minecraft",
    labels={"org.minecraft-portal.server": "survival"},
)


def test_docker_runtime_makes_the_container_anew_and_safe() -> None:
    api = Docker({("GET", "/containers/mc-survival/json"): [(200, mine({"Status": "exited", "ExitCode": 0}))]})
    engine.DockerRuntime("http://docker-proxy:2375", "mc-", api.send).run(SPEC)
    assert [(method, path) for method, path, _ in api.calls] == [
        ("GET", "/containers/mc-survival/json"),
        ("POST", f"/containers/{CONTAINER}/stop?t=60"),
        ("DELETE", f"/containers/{CONTAINER}?force=true"),
        ("POST", "/containers/create?name=mc-survival"),
        ("POST", "/containers/mc-survival/start"),
    ]
    body = api.calls[3][2]
    host = body["HostConfig"]
    assert host["Binds"] == [f"{HOST_DATA}/worlds/{'a' * 32}:/data"] and host["CapDrop"] == ["ALL"]
    assert host["SecurityOpt"] == ["no-new-privileges:true"] and host["Memory"] == host["MemorySwap"] == SPEC.memory
    assert host["PortBindings"] == {"25565/tcp": [{"HostPort": "25565"}]} and host["NetworkMode"] == "minecraft"
    assert (
        host["RestartPolicy"] == {"Name": "no"}
        and "Privileged" not in host
        and body["User"] == f"{os.getuid()}:{os.getgid()}"
    )
    assert body["Env"] == ["EULA=TRUE"]


def test_docker_runtime_pulls_a_missing_image() -> None:
    api = Docker(
        {
            ("GET", "/containers/mc-survival/json"): [(404, {"message": "no such container"})],
            ("POST", "/containers/create"): [(404, {"message": "no such image"}), (201, {"Id": "x"})],
        }
    )
    engine.DockerRuntime("http://docker-proxy:2375", "mc-", api.send).run(SPEC)
    paths = [path for _, path, _ in api.calls]
    assert "/images/create?fromImage=docker.io%2Fitzg%2Fminecraft-server&tag=stable" in paths
    assert paths.count("/containers/create?name=mc-survival") == 2


@pytest.mark.parametrize(
    ("state", "wanted"),
    [
        ({"Status": "running"}, "online"),
        ({"Status": "running", "Health": {"Status": "healthy"}}, "online"),
        ({"Status": "running", "Health": {"Status": "starting"}}, "starting"),
        ({"Status": "running", "Health": {"Status": "unhealthy"}}, "failed"),
        ({"Status": "restarting"}, "starting"),
        ({"Status": "exited", "ExitCode": 0}, "stopped"),
        ({"Status": "created"}, "stopped"),
        ({"Status": "exited", "ExitCode": 137}, "failed"),
        ({"Status": "dead"}, "failed"),
    ],
)
def test_docker_runtime_reads_the_state(state: dict[str, Any], wanted: str) -> None:
    api = Docker({("GET", "/containers/mc-survival/json"): [(200, mine(state))]})
    assert engine.DockerRuntime("http://docker-proxy:2375", "mc-", api.send).state("mc-survival") == wanted


def test_docker_runtime_never_touches_another_container() -> None:
    foreign: list[dict[str, Any]] = [
        {"Id": CONTAINER, "Config": {"Labels": {}}, "State": {}},
        mine({}, server="other"),
        mine({}) | {"Id": "x"},
    ]
    for found in foreign:
        api = Docker({("GET", "/containers/mc-survival/json"): [(200, found)]})
        runtime = engine.DockerRuntime("http://docker-proxy:2375", "mc-", api.send)
        for act in (runtime.remove, runtime.stop):
            with pytest.raises(engine.DockerFailed, match="not the engine's"):
                act("mc-survival")
        assert [method for method, _, _ in api.calls] == ["GET", "GET"]
    broken = Docker({("GET", "/containers/mc-survival/json"): [(500, None)]})
    with pytest.raises(engine.DockerFailed, match="500"):
        engine.DockerRuntime("http://x:1", "mc-", broken.send).state("mc-survival")
    absent = Docker({("GET", "/containers/mc-survival/json"): [(404, None)]})
    assert engine.DockerRuntime("http://x:1", "mc-", absent.send).state("mc-survival") == "stopped"
    refused = Docker(
        {("POST", "/containers/create"): [(409, None)], ("GET", "/containers/mc-survival/json"): [(404, None)]}
    )
    with pytest.raises(engine.DockerFailed, match="409"):
        engine.DockerRuntime("http://x:1", "mc-", refused.send).run(SPEC)


def test_docker_runtime_says_when_docker_cannot_be_reached() -> None:
    with pytest.raises(engine.DockerFailed, match="cannot be reached"):
        engine.DockerRuntime("http://127.0.0.1:9", "mc-").state("mc-survival")


def test_image_and_tag() -> None:
    assert engine.image_and_tag("itzg/minecraft-server") == ("itzg/minecraft-server", "latest")
    assert engine.image_and_tag("registry:5000/mc") == ("registry:5000/mc", "latest")
    assert engine.image_and_tag("registry:5000/mc:java21") == ("registry:5000/mc", "java21")


# The settings.


@pytest.fixture(name="environment")
def fixture_environment(tmp_path: pathlib.Path) -> dict[str, str]:
    (tmp_path / "secret").write_text("s" * 40)
    return {
        "SECRET_FILE": str(tmp_path / "secret"),
        "MODE": "engine",
        "SERVER_BACKEND": "docker",
        "DOCKER_URL": "http://docker-proxy:2375",
        "DOCKER_HOST_DATA_DIR": "/srv/minecraft/engine/",
    }


def test_the_engines_settings(environment: dict[str, str]) -> None:
    config = Config.from_env(environment | {"DOCKER_TIERS": "small=1024, large=8192", "DOCKER_NETWORK": "mc"})
    assert (config.mode, config.server_backend, config.docker_url) == ("engine", "docker", "http://docker-proxy:2375")
    assert config.docker_host_data_dir == "/srv/minecraft/engine" and config.docker_tiers == {
        "small": 1024,
        "large": 8192,
    }
    assert (config.docker_prefix, config.docker_port, config.docker_network) == ("mc-", 25565, "mc")
    assert config.docker_data_dir == pathlib.Path("/data/engine") and config.docker_create_needs == 2048 * MB
    # The other modes take SERVER_BACKEND alone: the engine's settings are not theirs.
    view = Config.from_env({"SECRET_FILE": environment["SECRET_FILE"], "SERVER_BACKEND": "docker", "DOCKER_URL": "x"})
    assert view.server_backend == "docker" and view.docker_url == ""
    assert Config.from_env({"SECRET_FILE": environment["SECRET_FILE"]}).server_backend == "files"


@pytest.mark.parametrize(
    "changes",
    [
        {"SERVER_BACKEND": "files"},
        {"SERVER_BACKEND": "k8s"},
        {"DOCKER_URL": "unix:///var/run/docker.sock"},
        {"DOCKER_URL": "http://user:pw@proxy:2375"},
        {"DOCKER_URL": "http://proxy:2375/v1.43"},
        {"DOCKER_HOST_DATA_DIR": "relative/path"},
        {"DOCKER_HOST_DATA_DIR": "/srv/../etc"},
        {"DOCKER_HOST_DATA_DIR": "/srv/a:/etc"},
        {"DOCKER_IMAGE": "Bad Image"},
        {"DOCKER_TIERS": "small=100"},
        {"DOCKER_TIERS": "Small=2048"},
        {"DOCKER_PREFIX": "-x"},
        {"DOCKER_NETWORK": "a b"},
        {"DOCKER_SERVER_TYPE": "paper"},
        {"MAX_SERVERS": "0"},
    ],
)
def test_an_unusable_engine_setting_is_refused(environment: dict[str, str], changes: dict[str, str]) -> None:
    with pytest.raises(ConfigError):
        Config.from_env(environment | changes)
