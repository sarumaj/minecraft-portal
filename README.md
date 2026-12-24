# minecraft-portal

The web portal of a family's Minecraft server, at one address behind a reverse proxy with
forward authentication (Traefik and Authelia):

- **`/` the modpack page**: the Modrinth modpack (`.mrpack`) the server runs, every uploaded
  pack with its size and date, downloads for the family; for the maintainers the upload of a
  new pack and the deletion of an old one (never the one the server runs).
- **`/join` the sign-up page**: a family member asks for a Minecraft name to be whitelisted,
  their own or a friend's, and sees their requests' states; a maintainer also sees the
  requests waiting and the recent decisions, and approves, denies or removes.

It replaces the File Browser pack page and the sign-up page of the HomeLab's `minecraft` role.
The server itself is never touched: the host's own scripts read what the portal writes
(`minecraft-pack` puts the server on the newest pack, `minecraft-whitelist` lets the approved
names in and sends the mails).

Flask with Jinja templates under gunicorn (Python 3.14), no JavaScript, no external asset;
English, German and Polish by the browser's `Accept-Language`; light and dark.

## Modes

One image, run as three containers, each with only the mounts it needs, so the one the family
reaches with every page view can never approve a name or change a pack:

| `MODE`   | Answers                                         | Writes                | Group checked                 |
|----------|-------------------------------------------------|-----------------------|-------------------------------|
| `view`   | the pages, the downloads, the family's requests | `requests.json` only  | family (maintainers see more) |
| `decide` | the maintainers' decisions                      | `decisions.json` only | maintainers                   |
| `packs`  | the maintainers' uploads and deletions          | the packs folder only | maintainers                   |

The privileged forms on the pages post to paths no page is at; the proxy sends those paths to
the writer containers, which answer with a redirect (303) back to the page.

## Routes

| Method | Path                                             | Mode     | What                                                        |
|--------|--------------------------------------------------|----------|-------------------------------------------------------------|
| GET    | `/`                                              | `view`   | the modpack page (family, maintainers)                      |
| GET    | `/packs/<name>`                                  | `view`   | a pack's download, as an attachment (family, maintainers)   |
| GET    | `/join`                                          | `view`   | the sign-up page (family, maintainers)                      |
| POST   | `/join`                                          | `view`   | a request (family), then 303 to `/join`                     |
| GET    | `/icon`, `/favicon.ico`                          | `view`   | the icon (the deployment's, else a neutral one)             |
| GET    | `/static/portal.css`                             | `view`   | the pages' style (every page, also the writers' answers)    |
| GET    | `/join/admin`                                    | `view`   | 303 to `/join` (the old maintainers' page, linked in mails) |
| GET    | `/files[/…]`, `/download[/…]`                    | `view`   | 301 to `/` (File Browser's and the old download page's)     |
| POST   | `/join/decide`                                   | `decide` | a decision (maintainers), then 303 to `/join`               |
| POST   | `/packs/upload`                                  | `packs`  | an upload (maintainers), then 303 to `/`                    |
| POST   | `/packs/delete`                                  | `packs`  | a deletion (maintainers), then 303 to `/`                   |
| GET    | `/join/decide`, `/packs/upload`, `/packs/delete` | any      | 303 to their page                                           |
| GET    | `/healthz`                                       | any      | `ok` (the image's health check)                             |

Every other path is 404 in every mode, and each mode answers 404 for the others' routes. A
form's answer names a fixed message (`?m=<key>`); nothing a person typed is ever reflected.

The proxy's routes, all behind the same forward authentication (which must pass
`Remote-User`, `Remote-Groups` and `Remote-Email` and strip the client's copies):

| Rule                                                                | Container |
|---------------------------------------------------------------------|-----------|
| `` Host(…) && Path(`/join/decide`) ``                               | `decide`  |
| `` Host(…) && (Path(`/packs/upload`) \|\| Path(`/packs/delete`)) `` | `packs`   |
| `` Host(…) ``                                                       | `view`    |

## Mounts

The container paths are the defaults of the environment below; the HomeLab paths are the role's
(`minecraft_data_dir` = `/data/apps/minecraft`, `minecraft_project_dir` = `/opt/minecraft`).

| Container path        | HomeLab path                | `view` | `decide` | `packs` |
|-----------------------|-----------------------------|--------|----------|---------|
| `/run/secrets/portal` | the form secret (a file)    | ro     | ro       | ro      |
| `/data/requests`      | `<data>/signup`             | **rw** | ro       | –       |
| `/data/decisions`     | `<data>/signup-decisions`   | ro     | **rw**   | –       |
| `/data/status`        | `<data>/signup-status`      | ro     | –        | –       |
| `/data/packs`         | `<data>/packs`              | ro     | –        | **rw**  |
| `/data/applied`       | `<data>/applied` (optional) | ro     | –        | –       |
| `/branding`           | `<project>/branding`        | ro     | –        | –       |

`decide` reads the requests (to decide on what the page showed); `packs` reads `CURRENT.txt` in
the packs folder (to never delete the server's pack). The folders a mode writes must belong to
the user it runs as (the role's `minecraft_uid`, 25565, the image's default), as they do today.
The root file system can be read-only (`read_only: true`); nothing else is written, no `/tmp`
needed (gunicorn's worker heartbeat goes to `/dev/shm`, the tmpfs every container has). No network egress is needed: each container joins a network with the proxy alone.

## Environment

| Variable           | Default                          | What                                                               |
|--------------------|----------------------------------|--------------------------------------------------------------------|
| `MODE`             | `view`                           | `view`, `decide` or `packs`                                        |
| `SECRET_FILE`      | `/run/secrets/portal`            | the form secret, at least 32 characters, the same for all three    |
| `REQUESTS_FILE`    | `/data/requests/requests.json`   | the requests (`view` writes)                                       |
| `DECISIONS_FILE`   | `/data/decisions/decisions.json` | the decisions (`decide` writes)                                    |
| `STATUS_FILE`      | `/data/status/status.json`       | `minecraft-whitelist`'s status: the names' Minecraft accounts      |
| `PACKS_DIR`        | `/data/packs`                    | the uploaded packs and `CURRENT.txt`                               |
| `APPLIED_DIR`      | (none)                           | `minecraft-pack`'s applied folder, for its `.failed` marker        |
| `BRANDING_DIR`     | `/branding`                      | the icon: `icon.png`, `icon.svg` or `favicon.ico`, the first there |
| `FAMILY_GROUP`     | `family`                         | the group that uses the portal and asks                            |
| `MAINTAINER_GROUP` | `maintainers`                    | the group that decides, uploads and deletes                        |
| `RESERVED`         | (none)                           | names always let in (the inventory's), comma-separated             |
| `MAX_FRIENDS`      | `3`                              | pending requests for friends a person may have                     |
| `MAX_PER_DAY`      | `5`                              | requests a person may make a day                                   |
| `MAX_UPLOAD_MB`    | `256`                            | a pack's largest size (MB, 10^6 bytes)                             |
| `MIN_FREE_MB`      | `512`                            | the space an upload must leave free on the packs' disk             |
| `UPLOAD_SECONDS`   | `1800`                           | the time an upload may take                                        |
| `MAX_CONNECTIONS`  | `32`                             | connections served at once (more wait in the queue)                |
| `PORT`             | `8080`                           | the port                                                           |
| `TITLE`            | `Minecraft`                      | the name in the header and the tab                                 |

A wrong setting stops the container at its start (exit 2, the reason on stderr).

## File contracts

The files are those the old sign-up page and File Browser used, so the host's scripts need no
change.

**`requests.json`** (written by `view` alone, mode 0640, beside it `.requests.json.lock`): a
JSON list, one object per request, appended:

```json
{"id": "<16 hex>", "name": "<Minecraft name>", "kind": "self|friend", "note": "<≤200 chars>",
 "requested_by": "<Remote-User>", "requested_by_email": "<Remote-Email>", "created": "2026-12-14T10:00:00Z"}
```

**`decisions.json`** (written by `decide` alone): a JSON list of
`{"id", "name", "action": "approve|deny|remove", "by", "at"}`. A request's state is its
decisions applied in order: `pending`, then each decision its state allows (approve from
pending or denied, deny from pending, remove from approved) and that names the request's name.

Both are written under a lock, to a file beside them and renamed into place, at most 1.5 MB
(`minecraft-whitelist` reads 2 MB). Every entry matches what `minecraft-whitelist` accepts (a
name 3 to 16 of `A-Za-z0-9_`, a person's name 1 to 64 of `A-Za-z0-9._-`, …): a person whose
name does not is refused rather than written. Each mode reads the other's file as untrusted (no
link, regular, capped, every entry checked) and answers 503 when it is not as it should be.
Each mode locks only its own file (no folder is shared writable): a request and an approval of
an earlier denied request for the same name, at the same moment, can leave that name approved
once and pending once; the pending one cannot be approved then (the name is taken) and is denied.
`tests/golden/` holds the files of a scenario byte for byte, and `tests/whitelist_contract.py`
the host's own reading of them, copied from the role.

**`status.json`** (the host's, read only): `{"accounts": {"<name, lower case>": "<32 hex>"}}`.

**The packs folder**: `.mrpack` files and `CURRENT.txt`, which `minecraft-pack` writes (`The
server runs <name>` or `The server has no modpack yet`); the server runs the newest valid pack
by modification time. An upload is written as `.incoming-<16 hex>.mrpack` (hidden, so
`minecraft-pack` passes over it, and `.mrpack`, so its tidy-up leaves it), checked whole, then
linked to its name (never over another file, nor one differing only in case) and so appears at
once and complete. Leftovers of a broken-off upload are removed after a day. **`applied/.failed`**
(optional): the server's copy's name of the pack it did not become healthy with; shown as
*failed* when readable.

## Security

- **Who**: every request's groups are checked by the mode itself (`Remote-User` and
  `Remote-Groups`, which only the proxy can set: each container is on a network with the proxy
  alone). Pages and downloads: family or maintainers. A request: family. Decisions, uploads,
  deletions: maintainers.
- **Forms**: a token per form, person and hour (HMAC-SHA256 with the secret file, valid for
  the hour it was made and the 11 after); a POST with `Sec-Fetch-Site` other than
  `same-origin`/`none`, or an `Origin` other than the `Host`, is refused; forms must be `application/x-www-form-urlencoded` (uploads
  `multipart/form-data`) with an exact `Content-Length` (no chunked bodies), at most 4 KB.
- **Uploads**: read as they arrive (never whole in memory), the token before the file, the
  file's name from an allowlist (`[A-Za-z0-9][A-Za-z0-9 ._+-]{0,95}.mrpack`, no `..`), the size
  capped while reading and before (`Content-Length`), the disk's free space kept; then checked
  whole: a zip with `modrinth.index.json` (at most 16 MB) for the game `minecraft`, and every
  path in the zip and the index relative and inside it (no `..`, `/`, `\`, drive).
- **Deletions and downloads** take only a name the folder listing has (a regular file, no
  link, not hidden); no path is ever built from what a person sent. The server's pack, and any
  pack while the server's is not known, is never deleted.
- **Deadlines**: a form within 10 seconds, an upload within `UPLOAD_SECONDS`, a download within
  an hour, each socket read and write within 30 seconds; at most `MAX_CONNECTIONS` at once
  (gunicorn, one process with a thread each). The proxy sends the request line and headers whole.
- **Pages**: everything shown is escaped (Jinja's autoescape); a strict CSP (`default-src
  'none'`, the style the portal's own file, images from the portal, forms to the portal, no
  frames, no scripts, nothing inline), `nosniff`, `no-referrer`, `no-store`.
- **Files read** are capped (the request files 2 MB, the status 1 MB, the icon 1 MB) and never
  followed through a link.
- **Process**: non-root (25565), read-only root, no capabilities needed, no access log (the
  people's names), no network egress.

## Deployment (HomeLab)

The `minecraft` role runs the three containers in its own Compose project, from the image this
repository's CI publishes, in place of File Browser and the two sign-up containers:

```yaml
x-portal: &portal
  image: git.ciepiela.org/dawid/minecraft-portal:0.1.0  # a release (Releases); :main follows main
  user: "25565:25565"            # minecraft_uid
  read_only: true
  cap_drop: [ALL]
  security_opt: [no-new-privileges:true]
  mem_limit: 128m
  restart: unless-stopped
  environment: &env
    FAMILY_GROUP: family
    MAINTAINER_GROUP: maintainers
    RESERVED: Steve,Alex          # minecraft_whitelist
services:
  portal:
    <<: *portal
    environment: {<<: *env, MODE: view, APPLIED_DIR: /data/applied}
    volumes:
      - /opt/minecraft/portal.secret:/run/secrets/portal:ro
      - /data/apps/minecraft/signup:/data/requests
      - /data/apps/minecraft/signup-decisions:/data/decisions:ro
      - /data/apps/minecraft/signup-status:/data/status:ro
      - /data/apps/minecraft/packs:/data/packs:ro
      - /data/apps/minecraft/applied:/data/applied:ro
      - /opt/minecraft/branding:/branding:ro
    networks: {minecraft-portal: {aliases: [homelab-minecraft-portal]}}
  portal-decide:
    <<: *portal
    environment: {<<: *env, MODE: decide}
    volumes:
      - /opt/minecraft/portal.secret:/run/secrets/portal:ro
      - /data/apps/minecraft/signup:/data/requests:ro
      - /data/apps/minecraft/signup-decisions:/data/decisions
    networks: {minecraft-portal-decide: {aliases: [homelab-minecraft-portal-decide]}}
  portal-packs:
    <<: *portal
    environment: {<<: *env, MODE: packs, MAX_UPLOAD_MB: "256"}
    volumes:
      - /opt/minecraft/portal.secret:/run/secrets/portal:ro
      - /data/apps/minecraft/packs:/data/packs
    networks: {minecraft-portal-packs: {aliases: [homelab-minecraft-portal-packs]}}
networks:      # each with the proxy alone, internal (no way out)
  minecraft-portal: {internal: true}
  minecraft-portal-decide: {internal: true}
  minecraft-portal-packs: {internal: true}
```

The proxy's three routers as in [Routes](#routes), each through the forward authentication
that passes `Remote-User`, `Remote-Groups` and `Remote-Email`; the upload's router needs no body
limit below `MAX_UPLOAD_MB`. The role copies the start page's icon (192 pixels) to
`<project>/branding/icon.png`. The secret is one file for all three (the tokens name their
form, so one form's token is no other's); the old per-page secrets go.

## Development

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt --group dev
.venv/bin/black --check src tests && .venv/bin/pylint src tests && .venv/bin/pyright
.venv/bin/coverage run -m pytest && .venv/bin/coverage report
docker build -t minecraft-portal .
```

The tests use Flask's test client, and start `python -m minecraft_portal` (gunicorn) on a free
local port for what only the server does. `requirements.txt` pins what the image installs. CI (`.forgejo/workflows/ci.yml`) runs the same, builds the image, starts each mode once,
and pushes `git.ciepiela.org/dawid/minecraft-portal:main` and `:sha-<12>` from main (`:<version>`
and `:latest` from a tag `v<version>`), weekly too on a fresh base image.

## Releases

Commits follow [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`,
`docs:`, …). The release bot (HomeLab's `forgejo` role) runs weekly: when the commits since the
last tag or the hand-written `## Unreleased` section of [CHANGELOG.md](CHANGELOG.md) ask for a
release (a `feat` or `### Added` a minor version, a `fix`, `perf` or `refactor` a patch; below
1.0.0 a breaking change a minor, `.cz.toml`), it writes the version into `pyproject.toml` and
`minecraft_portal.__version__`, moves the `## Unreleased` text into a new section
`## X.Y.Z - <date>` below the then empty heading, commits
`chore(release): X.Y.Z` and tags `vX.Y.Z`. The tag's CI run pushes the image as `:X.Y.Z` and
`:latest` and makes the Forgejo release with that section as its notes; the pull requests it
took in get the label `released`. Write what a person should know under `## Unreleased` in the
pull request that changes it; without it, the section is made from the commits.

## License

MIT, see [LICENSE](LICENSE).
