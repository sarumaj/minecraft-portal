"""The join page and its two writers: a family member's request (view) and a maintainer's
decision (decide), each mode writing its own file alone; the limits, the groups checked on every
request, the tokens and the refusal of another site's POST, and the escaping of what people
typed."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from typing import Any, cast

import pytest
from conftest import NOW, PEOPLE, SECRET, Portal, handle, people, routes_of, family, maintainer, stranger, text, untimed

from minecraft_portal import app as portal
from minecraft_portal import signup
from minecraft_portal.security import make_token, token_valid


def ask(  # pylint: disable=too-many-arguments,too-many-positional-arguments  # a request's parts
    site: Portal, name: str, user: str = "alice", kind: str = "self", note: str = "", now: float = NOW
) -> Any:
    return site.post("/join", family(user), now=now, kind=kind, name=name, note=note)


def decide(site: Portal, action: str, request_id: str, name: str | None = None, user: str = "oscar") -> Any:
    shown = name if name is not None else str(next(s["name"] for s in site.states() if s["id"] == request_id))
    return site.post("/join/decide", maintainer(user), id=request_id, name=shown, action=action)


def only(site: Portal) -> dict[str, Any]:
    (state,) = site.states()
    return state


@pytest.mark.parametrize("name", ["Bob", "bob_1", "A" * 16, "___"])
def test_minecraft_names_are_taken(name: str) -> None:
    assert signup.valid_name(name) == name


@pytest.mark.parametrize("name", ["ab", "A" * 17, "bob 1", "bob-1", "böb", "", "bob\n"])
def test_other_names_are_refused(name: str) -> None:
    with pytest.raises(signup.Refused):
        signup.valid_name(name)


def test_a_family_member_asks_for_their_own_name(site: Portal) -> None:
    response = ask(site, "Bob_1")
    assert (response.status, response.headers["location"]) == (303, "/s/main/join?m=requested")
    state = only(site)
    assert {k: state[k] for k in ("name", "kind", "requested_by", "status", "note")} == {
        "name": "Bob_1",
        "kind": "self",
        "requested_by": "alice",
        "status": "pending",
        "note": "",
    }
    assert state["requested_by_email"] == "alice@example.org"


def test_a_family_member_vouches_for_a_friend_with_a_note(site: Portal) -> None:
    ask(site, "Carl", kind="friend", note="  my\tclassmate\x00 Carl ")
    assert only(site)["note"] == "my classmate Carl"
    assert only(site)["kind"] == "friend"


def test_a_note_for_oneself_is_dropped_and_a_long_one_refused(site: Portal) -> None:
    ask(site, "Bob_1", note="ignored")
    assert only(site)["note"] == ""
    response = ask(site, "Carl", kind="friend", note="x" * 201)
    assert response.headers["location"] == "/s/main/join?m=note"


@pytest.mark.parametrize(
    ("headers", "path"),
    [
        (stranger(), "/join"),
        ({"remote-groups": "family", "host": "mc.example.org"}, "/join"),
        (family(), "/join/decide"),
        (stranger(), "/join/decide"),
    ],
)
def test_the_groups_are_checked_by_the_writer_itself(site: Portal, headers: dict[str, str], path: str) -> None:
    response = site.post(path, headers, id="0" * 16, name="Bob_1", action="approve", kind="self")
    assert response.status == 403
    assert not (site.folder("requests") / "requests.json").exists()
    assert not (site.folder("decisions") / "decisions.json").exists()


def test_the_page_is_for_the_family_and_the_maintainers_alone(site: Portal) -> None:
    assert site.get("/s/main/join", stranger()).status == 403
    assert site.get("/s/main/join", {"host": "x"}).status == 403
    assert site.get("/s/main/join", family()).status == 200
    people(site.root, PEOPLE | {"max": {"groups": ["maintainers"]}})
    only_maintainer = {"remote-user": "max", "remote-groups": "maintainers"}
    page = site.get("/s/main/join", only_maintainer)
    assert page.status == 200
    # An admin outside the family decides, and (holding every permission) may ask too.
    assert 'action="/join"' in text(page)


def test_a_maintainer_outside_the_family_may_not_ask(site: Portal) -> None:
    response = site.post("/join", {"remote-user": "max", "remote-groups": "maintainers"}, name="Bob_1", kind="self")
    assert response.status == 403


def test_a_post_without_a_valid_token_changes_nothing(site: Portal) -> None:
    for token in ("", "nonsense", "1.2", make_token(SECRET, "request", "someone_else", NOW)):
        response = site.post("/join", family(), token=token, name="Bob_1", kind="self")
        assert response.headers["location"] == "/s/main/join?m=token"
    # A token for another form does not do either.
    response = site.post("/join", family(), token=make_token(SECRET, "decide", "alice", NOW), name="Bob_1")
    assert response.headers["location"] == "/s/main/join?m=token"
    assert not site.states()


def test_a_token_runs_out_after_its_hours() -> None:
    token = make_token(SECRET, "request", "alice", NOW)
    assert token_valid(SECRET, "request", "alice", token, NOW + 11 * 3600)
    assert not token_valid(SECRET, "request", "alice", token, NOW + 12 * 3600)
    assert not token_valid(SECRET, "request", "alice", token, NOW - 3600)
    assert not token_valid(SECRET, "request", "alice", token.replace(".", ".x"), NOW)
    assert not token_valid(SECRET, "request", "alice", "1" * 40 + ".ab", NOW)
    assert not token_valid(SECRET, "request", "alice", token[:-1] + "é", NOW)


@pytest.mark.parametrize(
    "extra",
    [
        {"sec-fetch-site": "cross-site"},
        {"sec-fetch-site": "same-site"},
        {"sec-fetch-site": "", "origin": "https://evil.example"},
        {"sec-fetch-site": "", "origin": "null"},
    ],
)
def test_a_post_from_another_site_is_refused(site: Portal, extra: dict[str, str]) -> None:
    response = site.post("/join", family() | extra, name="Bob_1", kind="self")
    assert response.status == 403
    assert not site.states()


def test_a_post_from_the_page_itself_passes(site: Portal) -> None:
    response = site.post("/join", family() | {"sec-fetch-site": "", "origin": "https://mc.example.org"}, name="Bob_1")
    assert response.headers["location"] == "/s/main/join?m=requested"


def test_a_form_of_another_type_or_too_large_is_refused(site: Portal) -> None:
    assert handle(site.view, "POST", "/join", family() | {"content-type": "text/plain"}, b"name=Bob_1").status == 415
    big = b"name=" + b"x" * 5000
    headers = family() | {"content-type": "application/x-www-form-urlencoded"}
    response = handle(site.view, "POST", "/join", headers, big)
    assert response.status == 413
    assert handle(site.view, "POST", "/join", headers, b"name=\xff\xfe").status == 400


def test_one_pending_request_of_ones_own(site: Portal) -> None:
    ask(site, "Bob_1")
    assert ask(site, "Bob_2").headers["location"] == "/s/main/join?m=own"


def test_up_to_three_friends_pending_besides_ones_own(site: Portal) -> None:
    for name in ("Carl", "Dora", "Emil"):
        assert ask(site, name, kind="friend").headers["location"] == "/s/main/join?m=requested"
    assert ask(site, "Fred", kind="friend").headers["location"] == "/s/main/join?m=friends"
    assert ask(site, "Bob_1").headers["location"] == "/s/main/join?m=requested"


def test_at_most_five_requests_a_day(site: Portal) -> None:
    for index, name in enumerate(("Aa1", "Bb2", "Cc3", "Dd4", "Ee5")):
        ask(site, name, kind="self", now=NOW + index)
        decide(site, "deny", site.states()[-1]["id"])
    assert ask(site, "Ff6", now=NOW + 10).headers["location"] == "/s/main/join?m=day"
    assert ask(site, "Ff6", now=NOW + 86401).headers["location"] == "/s/main/join?m=requested"


@pytest.mark.parametrize("name", ["Bob_1", "bob_1", "steve", "STEVE"])
def test_no_name_twice_nor_a_reserved_one(site: Portal, name: str) -> None:
    if name.casefold() == "bob_1":
        ask(site, "Bob_1", user="milo")
    assert ask(site, name).headers["location"] == "/s/main/join?m=taken"


def test_a_denied_or_removed_name_may_be_asked_for_again(site: Portal) -> None:
    ask(site, "Bob_1")
    decide(site, "deny", only(site)["id"])
    assert ask(site, "Bob_1").headers["location"] == "/s/main/join?m=requested"


def test_a_name_people_cannot_have_in_the_files_is_refused(site: Portal) -> None:
    response = site.post("/join", family("alice maria"), name="Bob_1", kind="self")
    assert response.status == 403 and "Your account name cannot be used here" in text(response)
    assert not site.states()


def test_a_maintainer_approves_denies_and_removes_logged_with_their_name(site: Portal) -> None:
    people(site.root, PEOPLE | {"milo": {"groups": ["family", "maintainers"]}})
    ask(site, "Bob_1")
    request_id = only(site)["id"]
    assert decide(site, "approve", request_id).headers["location"] == "/s/main/join?m=decided"
    assert only(site)["status"] == "approved"
    decide(site, "remove", request_id, user="milo")
    state = only(site)
    assert state["status"] == "removed"
    assert [(h["action"], h["by"]) for h in state["history"]] == [
        ("requested", "alice"),
        ("approve", "oscar"),
        ("remove", "milo"),
    ]


@pytest.mark.parametrize(
    ("first", "then"), [("approve", "deny"), ("deny", "remove"), ("approve", "approve"), (None, "remove")]
)
def test_decisions_only_from_their_states(site: Portal, first: str | None, then: str) -> None:
    ask(site, "Bob_1")
    request_id = only(site)["id"]
    if first:
        decide(site, first, request_id)
    assert decide(site, then, request_id).headers["location"] == "/s/main/join?m=state"


def test_a_denied_request_may_still_be_approved(site: Portal) -> None:
    ask(site, "Bob_1")
    decide(site, "deny", only(site)["id"])
    decide(site, "approve", only(site)["id"])
    assert only(site)["status"] == "approved"


def test_an_unknown_request_or_action_is_refused(site: Portal) -> None:
    ask(site, "Bob_1")
    assert decide(site, "approve", "f" * 16, name="Bob_1").headers["location"] == "/s/main/join?m=unknown"
    assert decide(site, "promote", only(site)["id"]).headers["location"] == "/s/main/join?m=unknown"


def test_a_request_whose_name_changed_since_the_page_showed_it_is_refused(site: Portal) -> None:
    ask(site, "Bob_1")
    assert decide(site, "approve", only(site)["id"], name="Bob_2").headers["location"] == "/s/main/join?m=changed"


def test_approving_a_name_twice_is_refused(site: Portal) -> None:
    ask(site, "Bob_1")
    first = only(site)["id"]
    decide(site, "deny", first)
    ask(site, "bob_1", user="milo")
    decide(site, "approve", site.states()[1]["id"])
    assert decide(site, "approve", first).headers["location"] == "/s/main/join?m=taken"


def test_the_view_mode_never_writes_a_decision_nor_the_decide_mode_a_request(site: Portal) -> None:
    # The view mode does not answer the decisions' path, the decide mode not the requests'.
    headers = maintainer() | {"content-type": "application/x-www-form-urlencoded", "sec-fetch-site": "same-origin"}
    for app, path in ((site.view, "/join/decide"), (site.decide, "/join"), (site.packs, "/join")):
        response = handle(app, "POST", path, headers, b"a=b")
        assert response.status in (303, 404)
    assert not (site.folder("decisions") / "decisions.json").exists()
    assert not (site.folder("requests") / "requests.json").exists()


def test_what_people_typed_is_escaped(site: Portal) -> None:
    ask(site, "Bob_1", kind="friend", note='<script>alert("x")</script>&')
    page = text(site.get("/s/main/join", maintainer()))
    assert "<script>" not in page
    assert "&lt;script&gt;alert(&#34;x&#34;)&lt;/script&gt;&amp;" in page
    # A message is a fixed text: an unknown one shows nothing.
    page = text(site.get("/s/main/join?m=<b>hi</b>", family()))
    assert "<b>hi</b>" not in page and "&lt;b&gt;" not in page


def test_the_requester_sees_their_own_requests_only(site: Portal) -> None:
    ask(site, "Bob_1")
    ask(site, "Carl", user="milo")
    page = text(site.get("/s/main/join", family()))
    assert "Bob_1" in page and "Carl" not in page
    assert 'action="/join/decide"' not in page


def test_the_maintainers_see_every_request_with_who_vouched_and_the_account(site: Portal) -> None:
    ask(site, "Alex_1", kind="friend", note="a classmate")
    page = text(site.get("/s/main/join", maintainer()))
    assert "Alex_1" in page and "asked by alice for a friend" in page and "a classmate" in page
    assert "account " + "0" * 32 in page
    assert page.count('action="/join/decide"') == 2  # approve and deny
    assert 'value="approve"' in page and 'value="deny"' in page and 'value="remove"' not in page


def test_the_maintainers_see_let_in_names_and_recent_denials_only(site: Portal) -> None:
    ask(site, "Bob_1")
    decide(site, "approve", only(site)["id"])
    ask(site, "Carl", user="milo", now=NOW)
    carl = site.states()[1]["id"]
    decide(site, "deny", carl)
    page = text(site.get("/s/main/join", maintainer()))
    assert 'value="remove"' in page and "Carl" in page
    # 31 days on, Carl's denial is no longer shown; Bob_1 is still let in.
    later = text(site.get("/s/main/join", maintainer(), now=NOW + 31 * 86400))
    assert "Carl" not in later and "Bob_1" in later


def test_the_old_maintainers_page_and_a_get_of_the_decisions_lead_to_the_page(site: Portal) -> None:
    for path, status in (("/join/admin", 301), ("/join/admin/", 301), ("/join", 301), ("/join/decide", 303)):
        response = site.get(path, maintainer())
        assert (response.status, response.headers["location"]) == (status, "/s/main/join")
    response = handle(site.decide, "GET", "/join/decide", maintainer(), b"")
    assert (response.status, response.headers["location"]) == (303, "/s/main/join")


def test_an_unreadable_file_of_the_other_mode_is_a_503(site: Portal) -> None:
    (site.folder("decisions") / "decisions.json").write_text("{not json")
    assert site.get("/s/main/join", family()).status == 503
    assert ask(site, "Bob_1").status == 503
    (site.folder("decisions") / "decisions.json").unlink()
    (site.folder("decisions") / "decisions.json").symlink_to(site.folder("status") / "status.json")
    assert site.get("/s/main/join", family()).status == 503


@pytest.mark.parametrize(
    "entry",
    [
        {"id": "../../etc", "name": "Bob_1", "action": "approve", "by": "oscar", "at": "2026-12-14T11:00:00Z"},
        {"id": "a" * 16, "name": "Bob 1", "action": "approve", "by": "oscar", "at": "2026-12-14T11:00:00Z"},
        {"id": "a" * 16, "name": "Bob_1", "action": "op", "by": "oscar", "at": "2026-12-14T11:00:00Z"},
        {"id": "a" * 16, "name": "Bob_1", "action": "approve", "by": "da wid", "at": "2026-12-14T11:00:00Z"},
        {"id": "a" * 16, "name": "Bob_1", "action": "approve", "by": "oscar", "at": "now"},
    ],
)
def test_a_decision_the_decide_mode_does_not_write_makes_the_page_unreadable(
    site: Portal, entry: dict[str, str]
) -> None:
    (site.folder("decisions") / "decisions.json").write_text(json.dumps([entry]))
    assert site.get("/s/main/join", family()).status == 503


def test_a_full_list_takes_no_more(site: Portal, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(signup, "OWN_MAX", 10)
    assert ask(site, "Bob_1").headers["location"] == "/s/main/join?m=full"
    assert not site.states()


def test_a_broken_status_file_hides_the_accounts_only(site: Portal) -> None:
    for content in ("[]", "{", '{"accounts": []}', '{"accounts": {"bob_1": "<b>"}}'):
        (site.folder("status") / "status.json").write_text(content)
        routes = routes_of(site.view)
        with site.view.test_request_context(headers=maintainer()):
            assert routes.accounts(cast(portal.Here, routes.here("main"))) == {}
    ask(site, "Bob_1")
    assert site.get("/s/main/join", maintainer()).status == 200


def test_a_request_of_an_unknown_kind_is_refused(site: Portal) -> None:
    assert ask(site, "Bob_1", kind="admin").headers["location"] == "/s/main/join?m=unknown"
    assert not site.states()


@pytest.mark.parametrize(
    "content",
    [
        '[{"id": "aaaaaaaaaaaaaaaa", "name": "Bob_1", "action": [], "by": "oscar", "at": "2026-12-14T11:00:00Z"}]',
        '[{"id": 1234567890123456, "name": "Bob_1", "action": "deny", "by": "oscar", "at": "2026-12-14T11:00:00Z"}]',
        "[" * 100_000 + "]" * 100_000,
    ],
)
def test_entries_of_the_wrong_type_or_too_deep_make_the_page_unreadable(site: Portal, content: str) -> None:
    (site.folder("decisions") / "decisions.json").write_text(content)
    assert site.get("/s/main/join", family()).status == 503


def test_those_who_decide_find_the_decisions_before_their_own_form_and_the_whitelist(site: Portal) -> None:
    assert ask(site, "Steve_22").status == 303
    shown = text(site.get("/s/main/join", maintainer()))
    # Their own form folded, the decisions before "Let a name in".
    assert '<details class="fold"><summary>Ask for a name to be let in</summary>' in shown
    assert shown.index("Waiting for a decision") < shown.index('id="h-direct"')
    # The request said once, with its date, in the "asked by" line.
    assert "asked by alice for themselves, 2026-" in untimed(shown) and "asked by alice, " not in shown
    # A family member who has not asked sees the form open; once asked, "Ask for another name".
    assert '<details class="fold" open><summary>Ask for a name to be let in</summary>' in text(
        site.get("/s/main/join", family("bob"))
    )
    assert '<details class="fold"><summary>Ask for another name</summary>' in text(site.get("/s/main/join", family()))
