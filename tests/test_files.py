"""The files page (slice 15 of the Aternos roadmap): the host's copy of a server's allowlisted
folders (SERVER_FILES_DIR/<id>/index.json, tree/), shown to its owner and the admins
(server.files), and an edit of a text file left as a file_write control request with its text
beside it; never a path outside the folders, a link, a mod, a secret, nor a stale version."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import hashlib
import json
import os
import pathlib
from typing import Any

import pytest
from conftest import INSTANCES, NOW, Portal, family, maintainer, make_config, text

from minecraft_portal import app as portal
from minecraft_portal import datafiles

CONFIG = b"# Lithium's settings\nmixin.ai = true\n"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def with_files(
    site: Portal, extra: list[dict[str, Any]] | None = None, instance: str = INSTANCES["creative"]
) -> pathlib.Path:
    """creative's files as the host copies them: config/lithium.properties and a data pack (not
    text), and view and control with SERVER_FILES_DIR."""
    root = site.root / "server-files"
    tree = root / "creative" / "tree" / "config"
    tree.mkdir(parents=True)
    (tree / "lithium.properties").write_bytes(CONFIG)
    entries = [
        {"path": "config/lithium.properties", "size": len(CONFIG), "sha256": digest(CONFIG), "text": True},
        {"path": "world/datapacks/terralith.zip", "size": 9_000_000, "sha256": "a" * 64, "text": False},
    ] + (extra or [])
    index = {"v": 1, "instance": instance, "updated": "2026-12-28T10:00:00Z", "files": entries}
    (root / "creative" / "index.json").write_text(json.dumps(index))
    for mode in ("view", "control"):
        setattr(site, mode, portal.create_app(make_config(site.root, mode, server_files_dir=root)))
    return root


def written(site: Portal) -> list[dict[str, Any]]:
    return [json.loads(path.read_text()) for path in sorted((site.root / "control").glob("*.json"))]


def edit(site: Portal, headers: dict[str, str] | None = None, **form: str) -> str:
    fields = {"file": "config/lithium.properties", "base": digest(CONFIG), "content": "mixin.ai = false\n"} | form
    answer = site.post("/server/files", headers or maintainer(), NOW, None, "creative", **fields)
    assert answer.status == 303, answer.status
    return answer.headers["location"].split("&c=")[0]


def test_without_server_files_dir_there_is_no_files_page(site: Portal) -> None:
    assert site.get("/s/creative/files", maintainer()).status == 404
    assert 'href="/s/creative/files"' not in text(site.get("/s/creative/", maintainer()))


def test_the_owner_sees_the_files_and_a_text_file(site: Portal) -> None:
    with_files(site)
    page = text(site.get("/s/creative/files", maintainer()))
    assert (
        "config/" in page
        and "world/datapacks/" in page
        and 'href="/s/creative/files/config/lithium.properties"' in page
    )
    assert 'href="/s/creative/files/world/datapacks/terralith.zip"' not in page
    shown = text(site.get("/s/creative/files/config/lithium.properties", maintainer()))
    assert "mixin.ai = true" in shown and 'action="/server/files"' in shown and digest(CONFIG) in shown


def test_the_files_are_a_tree_of_folders_with_their_counts(site: Portal) -> None:
    entry = {"size": 3, "sha256": "b" * 64, "text": True}
    with_files(
        site,
        [
            {"path": "config/voicechat/voicechat-server.properties"} | entry,
            {"path": "config/a/b/deep.toml"} | entry,
            {"path": "config/a/b/deeper.toml"} | entry,
        ],
    )
    page = text(site.get("/s/creative/files", maintainer()))
    # The top folders open, the others closed; a folder of one folder alone joined to it.
    assert '<details class="tree-folder" data-folder="config" open>' in page
    assert '<details class="tree-folder" data-folder="world/datapacks" open>' in page
    assert '<details class="tree-folder" data-folder="config/a/b">' in page
    assert '<details class="tree-folder" data-folder="config/voicechat">' in page
    assert 'data-folder="config/a"' not in page and "<code>a/b/</code>" in page
    assert "4 files" in page and "1 file<" in page and "2 files" in page
    # Its folders before its files, each by name.
    assert page.index("<code>a/b/</code>") < page.index("<code>voicechat/</code>") < page.index("lithium.properties")


def test_the_tree_s_folders_and_files_are_sorted_and_counted() -> None:
    def entry(path: str) -> datafiles.Entry:
        return datafiles.Entry(path, 1, "a" * 64, True)

    index = datafiles.Index(
        tuple(map(entry, ("world/datapacks/t.zip", "config/b.txt", "config/x/y/z.txt", "config/a.txt")))
    )
    [config, world] = datafiles.tree(index)
    assert (config.name, config.path, config.count) == ("config", "config", 3)
    assert [item.name for item in config.files] == ["a.txt", "b.txt"]
    assert [(inner.name, inner.path, inner.count) for inner in config.folders] == [("x/y", "config/x/y", 1)]
    assert (world.name, world.path, world.count, world.folders) == ("world/datapacks", "world/datapacks", 1, [])


def test_managers_and_players_see_no_files(site: Portal) -> None:
    with_files(site)
    assert site.get("/s/creative/files", family("milo")).status == 403
    assert site.get("/s/creative/files", family()).status == 403
    assert (
        site.post("/server/files", family("milo"), NOW, None, "creative", file="config/lithium.properties").status
        == 403
    )


@pytest.mark.parametrize(
    "path",
    [
        "config/../server.properties",
        "mods/sodium.jar",
        "config/mods/x.toml",
        "config/FabricProxy-Lite.toml",
        "config/.hidden",
        "server.properties",
        "/etc/passwd",
        "config/secret.txt",
        "config/a.jar",
        "config/a.jar.",
        "config/MODS/x.toml",
        "config/x.toml ",
    ],
)
def test_a_path_outside_the_folders_or_refused_is_never_listed(site: Portal, path: str) -> None:
    assert not datafiles.path_ok(path)
    with_files(site, [{"path": path, "size": 3, "sha256": "b" * 64, "text": True}])
    assert path.rpartition("/")[2] not in text(site.get("/s/creative/files", maintainer())).replace("lithium", "")


def test_a_link_in_the_copy_is_not_followed(site: Portal) -> None:
    root = with_files(site)
    target = root / "creative" / "tree" / "config" / "lithium.properties"
    target.unlink()
    (site.root / "outside.txt").write_bytes(CONFIG)
    os.symlink(site.root / "outside.txt", target)
    shown = text(site.get("/s/creative/files/config/lithium.properties", maintainer()))
    assert "mixin.ai" not in shown and 'action="/server/files"' not in shown


def test_a_copy_not_of_the_listed_version_is_not_shown(site: Portal) -> None:
    root = with_files(site)
    (root / "creative" / "tree" / "config" / "lithium.properties").write_bytes(b"other\n")
    assert "changed since it was listed" in text(site.get("/s/creative/files/config/lithium.properties", maintainer()))


def test_an_edit_is_left_for_the_host_with_its_text(site: Portal) -> None:
    with_files(site)
    assert edit(site) == "/s/creative/files?m=file_asked"
    [request] = written(site)
    assert request["action"] == "file_write" and request["path"] == "config/lithium.properties"
    assert request["base"] == digest(CONFIG) and request["by"] == "oscar"
    content = site.root / "control" / request["content_file"]
    assert content.read_text() == "mixin.ai = false\n" and oct(content.stat().st_mode & 0o777) == "0o640"


@pytest.mark.parametrize(
    ("form", "key"),
    [
        ({"base": "c" * 64}, "file_changed"),
        ({"file": "world/datapacks/terralith.zip"}, "file_unknown"),
        ({"file": "config/other.toml"}, "file_unknown"),
        ({"content": "a\0b"}, "file_invalid"),
        ({"content": CONFIG.decode()}, "file_unchanged"),
    ],
)
def test_an_edit_not_as_it_should_be_is_refused_and_leaves_nothing(
    site: Portal, form: dict[str, str], key: str
) -> None:
    with_files(site)
    assert edit(site, None, **form) == f"/s/creative/files?m={key}"
    assert not written(site) and not list((site.root / "control").glob("edit-*.txt"))


def test_an_index_of_another_instance_counts_as_none(site: Portal) -> None:
    with_files(site, instance="0" * 32)
    assert "has not listed its files yet" in text(site.get("/s/creative/files", maintainer()))
    assert edit(site) == "/s/creative/files?m=files_off"


def test_a_refused_request_leaves_no_text_behind(site: Portal, monkeypatch: pytest.MonkeyPatch) -> None:
    with_files(site)
    monkeypatch.setattr("minecraft_portal.control.WAITING_MAX", 0)
    assert edit(site) == "/s/creative/files?m=control_waiting"
    assert not list((site.root / "control").glob("edit-*.txt"))


def test_a_person_leaves_a_limited_number_of_edits_an_hour(site: Portal, monkeypatch: pytest.MonkeyPatch) -> None:
    with_files(site)
    monkeypatch.setattr("minecraft_portal.app.EDITS_PER_HOUR", 1)
    # The limit is made with the app: control again, now with one edit an hour.
    site.control = portal.create_app(make_config(site.root, "control", server_files_dir=site.root / "server-files"))
    assert edit(site) == "/s/creative/files?m=file_asked"
    assert edit(site, content="other\n") == "/s/creative/files?m=files_limit"
    assert len(list((site.root / "control").glob("edit-*.txt"))) == 1


def test_a_whole_64_kb_edit_fits_the_form(site: Portal) -> None:
    with_files(site)
    assert edit(site, content="é\n" * (datafiles.TEXT_MAX // 3)) == "/s/creative/files?m=file_asked"
