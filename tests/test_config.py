"""The settings from the environment: defaults, and a refusal of anything unusable, so a
container with a wrong setting stops at its start instead of running half-right."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import pathlib

import pytest

from minecraft_portal import __main__ as entry
from minecraft_portal import health
from minecraft_portal.config import MB, Config, ConfigError


@pytest.fixture(name="secret")
def fixture_secret(tmp_path: pathlib.Path) -> str:
    path = tmp_path / "secret"
    path.write_text("s" * 40 + "\n")
    return str(path)


def test_the_defaults(secret: str) -> None:
    config = Config.from_env({"SECRET_FILE": secret})
    assert config.mode == "view" and config.secret == b"s" * 40
    assert config.requests_dir == pathlib.Path("/data/requests")
    assert config.decisions_dir == pathlib.Path("/data/decisions")
    assert config.signup_status_dir == pathlib.Path("/data/status")
    assert config.packs_dir == pathlib.Path("/data/packs") and config.applied_dir is None
    assert (config.player_groups, config.admin_groups) == ({"family"}, {"maintainers"})
    assert (config.header_user, config.header_groups) == ("Remote-User", "Remote-Groups")
    assert (config.header_email, config.header_name) == ("Remote-Email", "Remote-Name")
    assert config.profiles_dir is None and config.mojang_check
    assert (config.max_friends, config.max_per_day, config.max_upload) == (3, 5, 256 * MB)
    assert config.port == 8080 and config.reserved == frozenset()
    assert config.imports_dir == pathlib.Path("/data/imports")
    assert config.import_status_dir == pathlib.Path("/data/import-status")
    assert (config.max_import, config.import_seconds) == (4096 * MB, 7200)
    assert config.control_dir == pathlib.Path("/data/control")
    assert config.control_status_file == pathlib.Path("/data/control-status/status.json")
    assert (config.backups_dir, config.starts_per_hour) == (pathlib.Path("/data/backups"), 3)
    assert config.servers == ("main",) and not config.read_only
    assert config.servers_status_file == pathlib.Path("/data/servers-status/status.json")
    assert config.people_file == pathlib.Path("/data/people/people.json")
    assert (config.sign_out_url, config.user_domain) == ("", "")


def test_every_setting(secret: str) -> None:
    config = Config.from_env(
        {
            "MODE": "packs",
            "SECRET_FILE": secret,
            "APPLIED_DIR": "/data/applied",
            "FAMILY_GROUP": "fam",
            "MAINTAINER_GROUP": "admins",
            "RESERVED": "Steve, Alex,069a79f4-44e9-4726-a5be-fca90e38aaf5",
            "MAX_FRIENDS": "0",
            "MAX_PER_DAY": "2",
            "MAX_UPLOAD_MB": "10",
            "MIN_FREE_MB": "0",
            "UPLOAD_SECONDS": "60",
            "MAX_CONNECTIONS": "4",
            "PORT": "9000",
            "TITLE": "Our server",
            "IMPORTS_DIR": "/srv/imports",
            "IMPORT_STATUS_DIR": "/srv/import-status",
            "REQUESTS_DIR": "/srv/requests",
            "DECISIONS_DIR": "/srv/decisions",
            "SIGNUP_STATUS_DIR": "/srv/signup-status",
            "SERVERS_STATUS_FILE": "/srv/servers.json",
            "PEOPLE_FILE": "/srv/people.json",
            "READ_ONLY": "1",
            "MAX_IMPORT_MB": "100",
            "IMPORT_SECONDS": "600",
            "CONTROL_DIR": "/srv/control",
            "CONTROL_STATUS_FILE": "/srv/control.json",
            "BACKUPS_DIR": "/srv/backups",
            "STARTS_PER_HOUR": "1",
            "SERVERS": "main, two",
            "SIGN_OUT_URL": "https://auth.example.org/logout?rd=https%3A%2F%2Fmc.example.org%2F",
            "USER_DOMAIN": "example.org",
        }
    )
    assert (config.control_dir, config.control_status_file, config.backups_dir) == (
        pathlib.Path("/srv/control"),
        pathlib.Path("/srv/control.json"),
        pathlib.Path("/srv/backups"),
    )
    assert config.starts_per_hour == 1 and config.servers == ("main", "two")
    assert config.sign_out_url == "https://auth.example.org/logout?rd=https%3A%2F%2Fmc.example.org%2F"
    assert config.user_domain == "example.org"
    assert config.imports_dir == pathlib.Path("/srv/imports")
    assert config.import_status_dir == pathlib.Path("/srv/import-status")
    assert (config.requests_dir, config.decisions_dir, config.signup_status_dir) == (
        pathlib.Path("/srv/requests"),
        pathlib.Path("/srv/decisions"),
        pathlib.Path("/srv/signup-status"),
    )
    assert config.servers_status_file == pathlib.Path("/srv/servers.json") and config.read_only
    assert config.people_file == pathlib.Path("/srv/people.json")
    assert (config.max_import, config.import_seconds) == (100 * MB, 600)
    assert config.mode == "packs" and config.applied_dir == pathlib.Path("/data/applied")
    assert config.reserved == {"Steve", "Alex", "069a79f4-44e9-4726-a5be-fca90e38aaf5"}
    assert (config.max_upload, config.min_free, config.port, config.title) == (10 * MB, 0, 9000, "Our server")


@pytest.mark.parametrize(
    "changes",
    [
        {"MODE": "admin"},
        {"SECRET_FILE": "/nonexistent/secret"},
        {"FAMILY_GROUP": "a,b"},
        {"MAINTAINER_GROUP": ""},
        {"RESERVED": "not a name"},
        {"MAX_PER_DAY": "0"},
        {"MAX_UPLOAD_MB": "-1"},
        {"PORT": "eighty"},
        {"MAX_IMPORT_MB": "0"},
        {"IMPORT_SECONDS": "5"},
        {"STARTS_PER_HOUR": "0"},
        {"SERVERS": "Main"},
        {"SERVERS": ","},
        {"READ_ONLY": "yes"},
        # The single server's files of before: a folder per server now.
        {"REQUESTS_FILE": "/data/requests/requests.json"},
        {"DECISIONS_FILE": "/data/decisions/decisions.json"},
        {"STATUS_FILE": "/data/status/status.json"},
        {"IMPORT_STATUS_FILE": "/data/import-status/status.json"},
        {"SIGN_OUT_URL": "http://auth.example.org/logout"},
        {"SIGN_OUT_URL": "javascript:alert(1)"},
        {"SIGN_OUT_URL": "https://"},
        {"SIGN_OUT_URL": "https://[x/logout"},
        {"SIGN_OUT_URL": "https://auth.example.org/log out"},
        {"SIGN_OUT_URL": 'https://auth.example.org/"x'.replace('"', "\u00e4")},
        {"SIGN_OUT_URL": "https://auth.example.org/" + "x" * 2048},
        {"SIGN_OUT_URL": "https://auth.example.org:invalid/logout"},
        {"SIGN_OUT_URL": "https://auth.example.org:99999/logout"},
        {"SIGN_OUT_URL": "https://auth.example.org\\@evil.org/"},
        {"SIGN_OUT_URL": "https://user:pw@auth.example.org/logout"},
        {"USER_DOMAIN": "@example.org"},
        {"USER_DOMAIN": "example..org"},
    ],
)
def test_an_unusable_setting_is_refused(secret: str, changes: dict[str, str]) -> None:
    with pytest.raises(ConfigError):
        Config.from_env({"SECRET_FILE": secret} | changes)


def test_a_short_secret_is_refused(tmp_path: pathlib.Path) -> None:
    (tmp_path / "secret").write_text("short")
    with pytest.raises(ConfigError, match="32"):
        Config.from_env({"SECRET_FILE": str(tmp_path / "secret")})


@pytest.mark.parametrize("mode", ["imports", "control", "servers"])
def test_the_writers_modes_are_modes(secret: str, mode: str) -> None:
    assert Config.from_env({"SECRET_FILE": secret, "MODE": mode}).mode == mode


def test_the_program_stops_on_a_wrong_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MODE", "nonsense")
    assert entry.main() == 2


def test_the_health_check_fails_without_the_portal(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PORT", "1")
    assert health.main() == 1
    monkeypatch.setenv("PORT", "x")
    assert health.main() == 1
