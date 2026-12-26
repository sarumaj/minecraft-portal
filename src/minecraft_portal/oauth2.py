"""OAuth2 sign-in providers for the portal's own accounts (LOCAL_ACCOUNTS=1): a friend may link an
account at a provider to their local account (while accepting an invite, or later from their
profile) and sign in with it. No open sign-up: an identity not linked to an account signs nobody in.

Generic over providers that are plain OAuth2 (no OpenID Connect): the authorization code flow
with PKCE (S256) and a random state, for a confidential client; the code exchanged once at the
token endpoint, the access token used once for the user endpoint and never kept; the identity is
the provider's stable user id alone (never a name or a mail address, which people change). One
preset: Discord (scope identify, GET /users/@me's id, a snowflake). Every answer of the provider is
read over HTTPS, without redirects, within a few seconds and capped in size (oidc.fetch_https).
"""

from __future__ import annotations

import base64
import dataclasses
import re
import urllib.parse
import urllib.request
from typing import Any

from .oidc import Fetch, SignInFailed, fetch_https, json_object, pkce_challenge, quote


@dataclasses.dataclass(frozen=True)
class Preset:  # pylint: disable=too-many-instance-attributes  # a provider's facts, one field each
    """What a provider is: its endpoints, the scopes asked for, the user endpoint's field with the
    stable user id and the form that id must have."""

    name: str
    title: str
    authorize_url: str
    token_url: str
    user_url: str
    scopes: tuple[str, ...]
    id_field: str
    id_pattern: str


PRESETS = {
    "discord": Preset(
        name="discord",
        title="Discord",
        authorize_url="https://discord.com/oauth2/authorize",
        token_url="https://discord.com/api/oauth2/token",
        user_url="https://discord.com/api/users/@me",
        scopes=("identify",),
        id_field="id",
        id_pattern=r"[0-9]{15,25}",
    )
}


@dataclasses.dataclass(frozen=True)
class Provider:
    """A configured provider: its preset, the portal's client there and the redirect URI (by
    default <PUBLIC_URL>/auth/<name>/callback)."""

    preset: Preset
    client_id: str
    client_secret: str
    redirect_uri: str
    fetch: Fetch = fetch_https

    def authorize_url(self, state: str, verifier: str) -> str:
        """The provider's consent page for this sign-in (the code flow, PKCE S256)."""
        query = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "scope": " ".join(self.preset.scopes),
            "state": state,
            "code_challenge": pkce_challenge(verifier),
            "code_challenge_method": "S256",
            "prompt": "consent",
        }
        return f"{self.preset.authorize_url}?{urllib.parse.urlencode(query)}"

    def identity(self, code: str, verifier: str) -> str:
        """The stable user id of the person the code is for: the code exchanged (client_secret_basic,
        the PKCE verifier), the user endpoint asked with the access token once (then forgotten).
        SignInFailed when anything is not as it should be."""
        form = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": self.redirect_uri,
            "code_verifier": verifier,
        }
        basic = base64.b64encode(f"{quote(self.client_id)}:{quote(self.client_secret)}".encode()).decode("ascii")
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
            "Authorization": f"Basic {basic}",
        }
        request = urllib.request.Request(
            self.preset.token_url, urllib.parse.urlencode(form).encode(), headers, method="POST"
        )
        status, body = self.fetch(request)
        if status != 200:
            raise SignInFailed(f"the token endpoint answered {status}")
        tokens = json_object(body, "the token endpoint's answer")
        access: Any = tokens.get("access_token")
        if not isinstance(access, str) or not access or str(tokens.get("token_type", "")).lower() != "bearer":
            raise SignInFailed("the token endpoint gave no bearer token")
        request = urllib.request.Request(
            self.preset.user_url, headers={"Accept": "application/json", "Authorization": f"Bearer {access}"}
        )
        status, body = self.fetch(request)
        if status != 200:
            raise SignInFailed(f"the user endpoint answered {status}")
        found: Any = json_object(body, "the user endpoint's answer").get(self.preset.id_field)
        if not isinstance(found, str) or not re.fullmatch(self.preset.id_pattern, found):
            raise SignInFailed("the user endpoint gave no user id")
        return found
