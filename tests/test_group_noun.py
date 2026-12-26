"""The word the pages use for the people of FAMILY_GROUP (GROUP_NOUN, default "friends"): every
text that names that group takes it, whatever the group's own name; no text names "family"."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import pathlib
import re

import pytest
from conftest import Portal, family, handle, maintainer, make_config, stranger, text

from minecraft_portal import app as portal
from minecraft_portal import texts, ui
from minecraft_portal.config import Config, ConfigError

FAMILY = re.compile(r"\bfamil(y|ies)\b", re.IGNORECASE)
TEMPLATES = pathlib.Path(portal.__file__).parent / "templates"
# The pages a member, a maintainer and a stranger see.
PAGES = ("/servers", "/s/main/", "/s/main/join", "/s/main/packs", "/s/creative/access", "/new", "/deleted")


@pytest.fixture(name="secret")
def fixture_secret(tmp_path: pathlib.Path) -> str:
    path = tmp_path / "secret"
    path.write_text("s" * 40 + "\n")
    return str(path)


def test_the_noun_is_friends_unless_set(secret: str) -> None:
    assert Config.from_env({"SECRET_FILE": secret}).group_noun == "friends"
    assert Config.from_env({"SECRET_FILE": secret, "GROUP_NOUN": "  "}).group_noun == "friends"
    assert Config.from_env({"SECRET_FILE": secret, "GROUP_NOUN": " family "}).group_noun == "family"
    assert Config.from_env({"SECRET_FILE": secret, "GROUP_NOUN": "club  members"}).group_noun == "club members"


@pytest.mark.parametrize("noun", ["x" * 41, "fam\x00ily", "fam\u200bily"])
def test_an_unusable_noun_is_refused(secret: str, noun: str) -> None:
    with pytest.raises(ConfigError, match="GROUP_NOUN"):
        Config.from_env({"SECRET_FILE": secret, "GROUP_NOUN": noun})


def test_no_text_names_the_family() -> None:
    assert not [key for key, value in texts.TEXTS.items() if FAMILY.search(value)]


def test_no_template_names_the_family_to_the_reader() -> None:
    for template in TEMPLATES.glob("*.html"):
        # Jinja's comments, statements and expressions are code; what is left is what users read.
        shown = re.sub(r"\{#.*?#\}|\{%.*?%\}|\{\{.*?\}\}", "", template.read_text(), flags=re.DOTALL)
        assert not FAMILY.search(shown), template.name


def test_the_pages_say_friends_by_default(site: Portal) -> None:
    front = text(handle(site.view, "GET", "/", {"host": "mc.example.org"}))
    assert "Our own Minecraft servers for friends." in front and "Signing in is for friends." in front
    assert "Every server for friends," in text(handle(site.view, "GET", "/servers", family()))
    assert "This page is only for friends." in text(handle(site.view, "GET", "/servers", stranger()))
    access = text(handle(site.view, "GET", "/s/creative/access", maintainer()))
    assert "Someone in the friends group." in access
    for path in PAGES:
        for who in (family(), maintainer(), stranger()):
            assert not FAMILY.search(text(handle(site.view, "GET", path, who))), path
    assert not FAMILY.search(front)


def test_the_pages_say_the_configured_noun(site: Portal) -> None:
    view = portal.create_app(make_config(site.root, "view", group_noun="family"))
    front = text(handle(view, "GET", "/", {"host": "mc.example.org"}))
    assert "Our own Minecraft servers for family." in front and "Signing in is for family." in front
    assert "Every server for family," in text(handle(view, "GET", "/servers", family()))
    assert "This page is only for family." in text(handle(view, "GET", "/servers", stranger()))
    assert "Someone in the family group." in text(handle(view, "GET", "/s/creative/access", maintainer()))
    assert "friends." not in front


def test_the_noun_is_escaped(site: Portal) -> None:
    view = portal.create_app(make_config(site.root, "view", group_noun="<b>us</b>"))
    page = text(handle(view, "GET", "/servers", stranger()))
    assert "This page is only for &lt;b&gt;us&lt;/b&gt;." in page and "<b>us</b>" not in page


def test_every_text_with_the_group_takes_the_noun() -> None:
    keys = [key for key, value in texts.TEXTS.items() if "{group}" in value]
    assert len(keys) == 8
    words = ui.Words("family")
    for key in keys:
        shown = str(words(key))
        assert "family" in shown and "{group}" not in shown and "friends" not in shown, key
    assert str(words("grant_nobody")) == (
        "Everybody in the family group manages it already, or the group is not known yet."
    )
