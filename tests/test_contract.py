"""The file contract with the host's whitelist job: requests.json and decisions.json as
the portal writes them, byte for byte (golden files), read by the host's own code
(whitelist_contract.py) into the same states and the same whitelist; and the files the old
sign-up page wrote are read by the portal as they are."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import itertools
import json
import os
import pathlib

import pytest
import whitelist_contract as host
from conftest import NOW, PEOPLE, Portal, family, maintainer, people

from minecraft_portal import signup

GOLDEN = pathlib.Path(__file__).parent / "golden"


@pytest.fixture(name="fixed_ids")
def fixture_fixed_ids(monkeypatch: pytest.MonkeyPatch) -> None:
    counter = itertools.count(1)

    def token_hex(_: int) -> str:
        return f"{next(counter):016x}"

    monkeypatch.setattr(signup.secrets, "token_hex", token_hex)


def scenario(site: Portal) -> None:
    """Requests and decisions covering every kind and action (milo an admin too: people.json)."""
    people(site.root, PEOPLE | {"milo": {"groups": ["family", "maintainers"], "minecraft": ["Alex"]}})
    site.post("/join", family("alice"), now=NOW, name="Bob_1", kind="self")
    site.post("/join", family("alice"), now=NOW + 60, name="Carl", kind="friend", note="my cousin")
    site.post("/join", family("milo"), now=NOW + 120, name="Dora", kind="self")
    states = {s["name"]: s["id"] for s in site.states()}
    site.post("/join/decide", maintainer(), now=NOW + 300, id=states["Bob_1"], name="Bob_1", action="approve")
    site.post("/join/decide", maintainer(), now=NOW + 360, id=states["Carl"], name="Carl", action="deny")
    site.post("/join/decide", maintainer(), now=NOW + 420, id=states["Dora"], name="Dora", action="approve")
    site.post("/join/decide", maintainer("milo"), now=NOW + 480, id=states["Dora"], name="Dora", action="remove")


@pytest.mark.usefixtures("fixed_ids")
def test_the_files_are_written_as_the_golden_files(site: Portal) -> None:
    scenario(site)
    for name, folder in (("requests.json", "requests"), ("decisions.json", "decisions")):
        written = (site.folder(folder) / name).read_text(encoding="utf-8")
        assert written == (GOLDEN / name).read_text(encoding="utf-8"), name


@pytest.mark.usefixtures("fixed_ids")
def test_the_host_reads_them_into_the_same_states_and_whitelist(site: Portal) -> None:
    scenario(site)
    requests_file = site.folder("requests") / "requests.json"
    decisions_file = site.folder("decisions") / "decisions.json"
    requests = host.valid_requests(host.read_untrusted(requests_file), requests_file)
    decisions = host.valid_decisions(host.read_untrusted(decisions_file), decisions_file)
    host_states = {s["name"]: s["status"] for s in host.request_states(requests, decisions)}
    portal_states = {s["name"]: s["status"] for s in site.states()}
    assert host_states == portal_states == {"Bob_1": "approved", "Carl": "denied", "Dora": "removed"}
    assert host.whitelist(["Steve"], host.request_states(requests, decisions)) == ["Steve", "Bob_1"]


def test_the_golden_files_pass_the_host_and_the_portal() -> None:
    for name, check in (("requests.json", host.valid_requests), ("decisions.json", host.valid_decisions)):
        path = GOLDEN / name
        assert check(host.read_untrusted(path), path)
    assert signup.read_requests(GOLDEN / "requests.json")
    assert signup.read_decisions(GOLDEN / "decisions.json")


def test_the_old_sign_up_pages_files_are_read_as_they_are(site: Portal) -> None:
    """The old page wrote the same entries (json.dumps, indent 1): the portal takes them over."""
    old_requests = [
        {
            "id": "0123456789abcdef",
            "name": "Old_1",
            "kind": "friend",
            "note": "from before",
            "requested_by": "alice",
            "requested_by_email": "alice@example.org",
            "created": "2026-12-01T10:00:00Z",
        }
    ]
    old_decisions = [
        {"id": "0123456789abcdef", "name": "Old_1", "action": "approve", "by": "oscar", "at": "2026-12-01T11:00:00Z"}
    ]
    (site.folder("requests") / "requests.json").write_text(json.dumps(old_requests, indent=1))
    (site.folder("decisions") / "decisions.json").write_text(json.dumps(old_decisions, indent=1))
    assert [(s["name"], s["status"]) for s in site.states()] == [("Old_1", "approved")]
    # A new request is appended; the old entry stays as it was.
    site.post("/join", family("milo"), name="New_1", kind="self")
    entries = json.loads((site.folder("requests") / "requests.json").read_text())
    assert entries[0] == old_requests[0] and entries[1]["name"] == "New_1"


def test_the_files_are_written_whole_and_not_world_readable(site: Portal) -> None:
    site.post("/join", family(), name="Bob_1", kind="self")
    path = site.folder("requests") / "requests.json"
    assert os.stat(path).st_mode & 0o777 == 0o640
    # Nothing left beside it but its lock.
    assert sorted(p.name for p in path.parent.iterdir()) == [".requests.json.lock", "requests.json"]


def test_a_request_whose_verified_mark_is_no_boolean_is_refused(tmp_path: pathlib.Path) -> None:
    """requested_by_email_verified, when there (a request of before has none), is true or false."""
    entry = json.loads((GOLDEN / "requests.json").read_text(encoding="utf-8"))[0]
    path = tmp_path / "requests.json"
    path.write_text(json.dumps([{key: value for key, value in entry.items() if key != "requested_by_email_verified"}]))
    assert signup.read_requests(path)
    path.write_text(json.dumps([entry | {"requested_by_email_verified": "yes"}]))
    with pytest.raises(signup.Unreadable):
        signup.read_requests(path)
