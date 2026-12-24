# minecraft-portal

The web portal of a family's Minecraft server, at one address behind a reverse proxy with
forward authentication (Traefik and Authelia):

- **`/` the modpack page**: the Modrinth modpack (`.mrpack`) the server runs, every uploaded
  pack with its size and date, downloads for the family; for the maintainers the upload of a
  new pack and the deletion of an old one (never the one the server runs).
- **`/server` the server page**: the server's state (online, starting, sleeping, stopped,
  failed, being changed), who is online, its Minecraft version and modpack, for everyone signed
  in; any family member may start it while it does not run (sleeping, stopped, failed or its
  state not known: the Aternos model); the
  maintainers also stop and restart it, give and take operator rights, kick, ban and pardon, and
  change a few safe settings.
- **`/join` the sign-up page**: a family member asks for a Minecraft name to be whitelisted,
  their own or a friend's, and sees their requests' states; a maintainer also sees the
  requests waiting and the recent decisions, and approves, denies or removes.
- **`/import` the world import page** (maintainers): a world from another Minecraft Java server,
  uploaded as its folder's or its backup's archive (`.zip`, `.tar.gz`), with what to bring
  besides the map (the players' data, the Nether and the End, the mods' data, the settings); the
  imports with the state the host reports, and the cancellation of one that waits. As often as
  wanted: each import replaces the world.
- **`/backups` the world backups page** (maintainers): every world backup with its time, why it
  was made and its size, its download, its restore, and a backup now.

It replaces the File Browser pack page and the sign-up page of the HomeLab's `minecraft` role.
The server itself is never touched: the host's own scripts read what the portal writes
(`minecraft-pack` puts the server on the newest pack, `minecraft-whitelist` lets the approved
names in and sends the mails, `minecraft-import` checks an uploaded world and puts it in place,
`minecraft-control` starts, stops and backs up the server, puts it to sleep when nobody plays,
and reports its state).

Flask with Jinja templates under gunicorn (Python 3.14), no JavaScript, no external asset;
English only (`<html lang="en">`); light and dark. Every page has the same frame: a skip link,
the top bar (the icon and the site's name, the pages, who is signed in and the sign-out link
when `SIGN_OUT_URL` is set) and the footer (`minecraft-portal <version>`, who is signed in).

## Modes

One image, run as five containers, each with only the mounts it needs, so the one the family
reaches with every page view can never approve a name, change a pack, import a world or act on
the server:

| `MODE`    | Answers                                         | Writes                  | Group checked                 |
|-----------|-------------------------------------------------|-------------------------|-------------------------------|
| `view`    | the pages, the downloads, the family's requests | `requests.json` only    | family (maintainers see more) |
| `decide`  | the maintainers' decisions                      | `decisions.json` only   | maintainers                   |
| `packs`   | the maintainers' uploads and deletions          | the packs folder only   | maintainers                   |
| `imports` | the maintainers' world uploads and cancels      | the imports folder only | maintainers                   |
| `control` | the starts, the maintainers' server controls    | the control folder only | family starts, maintainers    |

The privileged forms on the pages post to paths no page is at; the proxy sends those paths to
the writer containers, which answer with a redirect (303) back to the page.

## Routes

| Method | Path                          | Mode      | What                                                        |
|--------|-------------------------------|-----------|-------------------------------------------------------------|
| GET    | `/`                           | `view`    | the modpack page (family, maintainers)                      |
| GET    | `/packs/<name>`               | `view`    | a pack's download, as an attachment (family, maintainers)   |
| GET    | `/join`                       | `view`    | the sign-up page (family, maintainers)                      |
| POST   | `/join`                       | `view`    | a request (family), then 303 to `/join`                     |
| GET    | `/import`                     | `view`    | the world import page (maintainers)                         |
| GET    | `/server[?server=<id>]`       | `view`    | the server page (family, maintainers)                       |
| GET    | `/backups`                    | `view`    | the world backups page (maintainers)                        |
| GET    | `/backups/<name>`             | `view`    | a world backup's download, as an attachment (maintainers)   |
| GET    | `/icon`, `/favicon.ico`       | `view`    | the icon (the deployment's, else a neutral one)             |
| GET    | `/static/portal.css`          | `view`    | the pages' style (every page, also the writers' answers)    |
| GET    | `/join/admin`                 | `view`    | 303 to `/join` (the old maintainers' page, linked in mails) |
| GET    | `/files[/…]`, `/download[/…]` | `view`    | 301 to `/` (File Browser's and the old download page's)     |
| POST   | `/join/decide`                | `decide`  | a decision (maintainers), then 303 to `/join`               |
| POST   | `/packs/upload`               | `packs`   | an upload (maintainers), then 303 to `/`                    |
| POST   | `/packs/delete`               | `packs`   | a deletion (maintainers), then 303 to `/`                   |
| POST   | `/import/upload`              | `imports` | a world's archive (maintainers), then 303 to `/import`      |
| POST   | `/import/cancel`              | `imports` | a waiting import cancelled (maintainers), then 303 back     |
| POST   | `/server/start`               | `control` | a start (family, maintainers), then 303 to `/server`        |
| POST   | `/server/stop`, `/restart`    | `control` | a stop, a restart (maintainers), then 303 to `/server`      |
| POST   | `/server/players`             | `control` | op, deop, kick, ban, pardon (maintainers), then 303 back    |
| POST   | `/server/settings`            | `control` | the settings (maintainers), then 303 to `/server`           |
| POST   | `/backups/create`, `/restore` | `control` | a backup now, a restore (maintainers), then 303 back        |
| GET    | the writers' paths above      | any       | 303 to their page                                           |
| GET    | `/healthz`                    | any       | `ok` (the image's health check)                             |

Every other path is 404 in every mode, and each mode answers 404 for the others' routes. A
form's answer names a fixed message (`?m=<key>`); nothing a person typed is ever reflected.

The proxy's routes, all behind the same forward authentication (which must pass
`Remote-User`, `Remote-Groups` and `Remote-Email`, optionally `Remote-Name`, and strip the
client's copies):

| Rule                                                                                        | Container |
|---------------------------------------------------------------------------------------------|-----------|
| `` Host(…) && Path(`/join/decide`) ``                                                       | `decide`  |
| `` Host(…) && (Path(`/packs/upload`) \|\| Path(`/packs/delete`)) ``                         | `packs`   |
| `` Host(…) && (Path(`/import/upload`) \|\| Path(`/import/cancel`)) ``                       | `imports` |
| `` Host(…) && (Path(`/server/start`) \|\| … \|\| Path(`/backups/restore`)) `` (the 7 paths) | `control` |
| `` Host(…) ``                                                                               | `view`    |

## Mounts

The container paths are the defaults of the environment below; the HomeLab paths are the role's
(`minecraft_data_dir` = `/data/apps/minecraft`, `minecraft_project_dir` = `/opt/minecraft`).

| Container path         | HomeLab path                | `view` | `decide` | `packs` | `imports` | `control` |
|------------------------|-----------------------------|--------|----------|---------|-----------|-----------|
| `/run/secrets/portal`  | the form secret (a file)    | ro     | ro       | ro      | ro        | ro        |
| `/data/requests`       | `<data>/signup`             | **rw** | ro       | –       | –         | –         |
| `/data/decisions`      | `<data>/signup-decisions`   | ro     | **rw**   | –       | –         | –         |
| `/data/status`         | `<data>/signup-status`      | ro     | –        | –       | –         | –         |
| `/data/packs`          | `<data>/packs`              | ro     | –        | **rw**  | –         | –         |
| `/data/applied`        | `<data>/applied` (optional) | ro     | –        | –       | –         | –         |
| `/data/imports`        | `<data>/imports`            | ro     | –        | –       | **rw**    | –         |
| `/data/import-status`  | `<data>/import-status`      | ro     | –        | –       | ro        | –         |
| `/data/control`        | `<data>/control`            | –      | –        | –       | –         | **rw**    |
| `/data/control-status` | `<data>/control-status`     | ro     | –        | –       | –         | ro        |
| `/data/backups`        | `<data>/world-backups`      | ro     | –        | –       | –         | –         |
| `/branding`            | `<project>/branding`        | ro     | –        | –       | –         | –         |

`decide` reads the requests (to decide on what the page showed); `packs` reads `CURRENT.txt` in
the packs folder (to never delete the server's pack); `imports` reads the host's status (to
cancel only an import that waits, and to count those not finished); `control` reads the host's
control status (to start only a server that does not run, and to count the requests not
finished). The statuses are the host's alone, in folders of their own that no container writes:
none can report an import done or a server online. `view` reads the world backups for their
download (the host makes them readable by the portal's user). The
folders a mode writes must belong to the user it runs as (the role's `minecraft_uid`, 25565, the
image's default), as they do today.
The root file system can be read-only (`read_only: true`); nothing else is written, no `/tmp`
needed (gunicorn's worker heartbeat goes to `/dev/shm`, the tmpfs every container has). No network egress is needed: each container joins a network with the proxy alone.

## Environment

| Variable              | Default                            | What                                                               |
|-----------------------|------------------------------------|--------------------------------------------------------------------|
| `MODE`                | `view`                             | `view`, `decide`, `packs`, `imports` or `control`                  |
| `SECRET_FILE`         | `/run/secrets/portal`              | the form secret, at least 32 characters, the same for all five     |
| `REQUESTS_FILE`       | `/data/requests/requests.json`     | the requests (`view` writes)                                       |
| `DECISIONS_FILE`      | `/data/decisions/decisions.json`   | the decisions (`decide` writes)                                    |
| `STATUS_FILE`         | `/data/status/status.json`         | `minecraft-whitelist`'s status: the names' Minecraft accounts      |
| `PACKS_DIR`           | `/data/packs`                      | the uploaded packs and `CURRENT.txt`                               |
| `APPLIED_DIR`         | (none)                             | `minecraft-pack`'s applied folder, for its `.failed` marker        |
| `IMPORTS_DIR`         | `/data/imports`                    | the world archives and their requests (`imports` writes)           |
| `IMPORT_STATUS_FILE`  | `/data/import-status/status.json`  | `minecraft-import`'s status: each import's state                   |
| `CONTROL_DIR`         | `/data/control`                    | the control requests (`control` writes)                            |
| `CONTROL_STATUS_FILE` | `/data/control-status/status.json` | `minecraft-control`'s status: the server, players, requests        |
| `BACKUPS_DIR`         | `/data/backups`                    | the world backups (`view` lists and serves them)                   |
| `STARTS_PER_HOUR`     | `3`                                | starts a person may ask for an hour                                |
| `SERVERS`             | `main`                             | the servers' ids the control forms may name, comma-separated       |
| `BRANDING_DIR`        | `/branding`                        | the icon: `icon.png`, `icon.svg` or `favicon.ico`, the first there |
| `FAMILY_GROUP`        | `family`                           | the group that uses the portal and asks                            |
| `MAINTAINER_GROUP`    | `maintainers`                      | the group that decides, uploads and deletes                        |
| `RESERVED`            | (none)                             | names always let in (the inventory's), comma-separated             |
| `MAX_FRIENDS`         | `3`                                | pending requests for friends a person may have                     |
| `MAX_PER_DAY`         | `5`                                | requests a person may make a day                                   |
| `MAX_UPLOAD_MB`       | `256`                              | a pack's largest size (MB, 10^6 bytes)                             |
| `MIN_FREE_MB`         | `512`                              | the space an upload must leave free on its folder's disk           |
| `UPLOAD_SECONDS`      | `1800`                             | the time an upload may take                                        |
| `MAX_IMPORT_MB`       | `4096`                             | a world's archive's largest size (MB, 10^6 bytes)                  |
| `IMPORT_SECONDS`      | `7200`                             | the time a world's upload may take                                 |
| `MAX_CONNECTIONS`     | `32`                               | connections served at once (more wait in the queue)                |
| `PORT`                | `8080`                             | the port                                                           |
| `TITLE`               | `Minecraft`                        | the name in the header and the tab                                 |
| `SIGN_OUT_URL`        | (none: no link)                    | the header's sign-out link, an `https://` address (see below)      |
| `USER_DOMAIN`         | (none)                             | a `Remote-User` of `<name>@<USER_DOMAIN>` is `<name>` (see below)  |

A wrong setting stops the container at its start (exit 2, the reason on stderr).

`SIGN_OUT_URL` is a plain link (GET), at most 2048 printable ASCII characters without spaces;
for Authelia its logout with the way back, URL-encoded:
`https://<authelia>/logout?rd=https%3A%2F%2F<portal host>%2F`. `USER_DOMAIN` is for an
Authelia whose users are mail addresses: the name the portal keeps (tokens, `by`,
`requested_by`) is the part before `@<USER_DOMAIN>`; any other address is refused.

## File contracts

The files are those the old sign-up page and File Browser used, so the host's scripts need no
change.

**`requests.json`** (written by `view` alone, mode 0640, beside it `.requests.json.lock`): a
JSON list, one object per request, appended:

```json
{"id": "<16 hex>", "name": "<Minecraft name>", "kind": "self|friend", "note": "<≤200 chars>",
 "requested_by": "<Remote-User>", "requested_by_email": "<Remote-Email>", "created": "2026-12-14T10:00:00Z"}
```

The note is a friend's alone: the form shows it only while "For a friend" is chosen (CSS), and a
request for oneself is written with `"note": ""` whatever was sent.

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

**The imports folder** (written by `imports` alone, read by the host's `minecraft-import`,
files 0640): per import, with `<id>` its UTC time and 8 random hex digits
(`20261224T101500Z-0123abcd`):

- `<id>.zip` or `<id>.tar.gz`: the archive as uploaded. Written as `.incoming-<16 hex>` (hidden:
  the host passes over it), its first bytes checked to be a zip's (`PK\x03\x04`) or a gzip's
  (`\x1f\x8b\x08`) as its name says, then linked to its name (never over another file).
- `<id>.json`: the request, written once the archive is in place (the host takes an import only
  with both; a request that cannot be written takes its archive away):

  ```json
  {"id": "<id>", "archive": "<id>.zip", "format": "zip|tar.gz", "name": "<the upload's name>",
   "size": 123, "parts": ["map", "players", "dimensions", "mods", "settings"], "player": "<name or empty>",
   "by": "<Remote-User>", "created": "2026-12-24T10:15:00Z"}
  ```

  `parts` always starts with `map`, then those chosen, in this order. `player` is the Minecraft
  name (`[A-Za-z0-9_]{3,16}`, or empty) a maintainer gives for a singleplayer world's or a Realm
  backup's own player (its data in `level.dat`): the host gives it that account. The upload's name matches
  `[A-Za-z0-9][A-Za-z0-9 ._+()-]{0,95}` and `.zip`, `.tar.gz` or `.tgz` (no `..`).
- `<id>.cancel` (empty): a maintainer cancelled the import while it waited (the status said
  `queued`, or nothing yet). The host looks for it under its lock right before it begins an
  import (and only then): it passes over a cancelled one and reports it `cancelled`; one it has
  begun goes on (the page says so: cancelled unless just begun).

At most three imports may be unfinished (no state, `queued` or `running`) when another is
uploaded. Leftovers of a broken-off upload are removed after a day (incoming files, and an
archive whose request was never written); everything else in the folder is the host's to remove
(it keeps the last few). Each writer serialises its own uploads only: when `packs` and `imports`
share a disk, `MIN_FREE_MB` is headroom for one upload of each at once.

**`import-status/status.json`** (the host's, read only, at most 1 MB):
`{"imports": {"<id>": {"state": "queued|running|done|failed|cancelled", "message": "<key>",
"notes": ["<key>", …], "updated": "<time>"}}}`. The page shows fixed texts for the keys it knows
(`message`: `waiting`, `running`, `done`, `cancelled`, `bad_request`, `bad_archive`,
`unsafe_archive`, `too_large`, `no_world`, `ambiguous_world`, `too_new`, `unknown_version`,
`no_space`, `unhealthy`, `rollback_failed`, `error`, `bedrock_world`; `notes`: `offline_players`, `no_players`,
`no_dimensions`, `no_mods`, `settings_applied`, `no_settings`, `gamerules_kept`,
`gamerules_partial`, `not_started`, `player_written`, `player_pending`, `player_unassigned`), a generic text for another; nothing the archive holds is ever shown. An
import without an entry is waiting.

**The control folder** (written by `control` alone, read by the host's `minecraft-control`,
files 0640): one request per action, `<id>.json` with `<id>` its UTC time and 8 random hex digits
(as an import's), written under a hidden name (`.incoming-<16 hex>.json`, which the host passes
over) and linked into place whole, never over another file:

```json
{"id": "<id>", "server": "main", "action": "start|stop|restart|backup|restore|op|deop|kick|ban|pardon|settings",
 "by": "<Remote-User>", "created": "2026-12-24T10:15:00Z",
 "player": "<Minecraft name, op|deop|kick|ban|pardon>",
 "backup": "<a name in the backups folder, restore>",
 "settings": {"difficulty": "peaceful|easy|normal|hard", "gamemode": "survival|creative|adventure",
              "pvp": "true|false", "view_distance": "3…32", "simulation_distance": "3…32",
              "max_players": "1…100"}}
```

`server` is the server the request is for, one of `SERVERS` (`[a-z0-9][a-z0-9-]{0,31}`; today
`main` alone: the forms carry it, `main` when they name none; a host's job takes the requests of
its own server). `player` matches `[A-Za-z0-9_]{3,16}`; `backup` `[A-Za-z0-9][A-Za-z0-9 ._+()-]{0,200}\.tar\.gz`
(no `..`); `settings` holds those a maintainer changed (any of the six, never one the status
says the deployment sets, nor one left as the page showed it, so a page shown before another
maintainer's change does not undo it), each one of its values. A start is written only while the status
says the server neither runs nor is being changed (`online`, `starting`, `busy`), no start waits
already for that server, and the person asked fewer than `STARTS_PER_HOUR` times in the last hour
(each server's starts apart) (counted from
the files: the host keeps finished requests' files a day). At most ten requests may be
unfinished (no state, `queued` or `running`). The checks and the write hold the folder's lock
(`flock` on the folder), so two requests at once cannot both pass them; a `Remote-User` that is
no person's name of `[A-Za-z0-9._-]{1,64}` is refused before (Security, Who). The host treats every request as untrusted (its
checks are its own) and does the work; nothing a person typed is ever sent to the server's
console but a checked Minecraft name. Leftovers of a broken-off write are removed after a day.

**`control-status/status.json`** (the host's, read only, at most 1 MB):

```json
{"servers": {"main": {
 "server": {"state": "online|starting|sleeping|stopped|failed|busy", "players": ["<name>"],
            "max_players": 20, "version": "<Minecraft version>", "pack": "<the server's copy>.mrpack",
            "sleep_minutes": 15, "updated": "<time>"},
 "players": {"ops": ["<name>"], "inventory_ops": ["<name>"], "bans": ["<name>"]},
 "settings": {"values": {"difficulty": "normal"}, "locked": ["max_players"], "restart_pending": false},
 "requests": {"<id>": {"action": "<action>", "by": "<Remote-User>", "created": "<time>",
                       "state": "queued|running|done|failed", "message": "<key>", "updated": "<time>"}}}}}
```

One entry per server id (each host job writes its own under the status file's lock); the server
page shows `?server=<id>` (one of `SERVERS`, `main` by default).

`sleep_minutes` 0: the server never sleeps. `ops` are the portal's operators (a maintainer may
take them back), `inventory_ops` the deployment's (shown, not changed). `values` are the settings
as they apply (the deployment's over the portal's over an imported server's), `locked` those the
deployment sets. Every field is checked (names, versions, the known values); a status older than
five minutes is shown as old. The page shows fixed texts for the message keys it knows
(`waiting`, `running`, `done`, `next_start`, `already_running`, `not_running`, `rate_limited`,
`no_pack`, `start_failed`, `stop_failed`, `unknown_backup`, `bad_backup`, `too_new`, `no_space`,
`unhealthy`, `rollback_failed`, `locked`, `inventory_op`, `bad_request`, `error`), a generic text
for another.

**The backups folder** (the host's, read only): the world backups, `*.tar.gz` of the names above
(hidden files, links and folders left out). The time is the one in the name
(`<YYYY-MM-DDTHHMMSSZ>-…`), else the file's; why it was made by its name: `-before-<pack>`
(a modpack switch), `-before-import-<id>`, `-before-restore`, `-manual`, `-replaced` (a restore
by hand), else other.

## Security

- **Who**: every request's groups are checked by the mode itself (`Remote-User` and
  `Remote-Groups`, which only the proxy can set: each container is on a network with the proxy
  alone). Pages and downloads: family or maintainers. A request: family. Decisions, uploads,
  deletions, the import page, world uploads and cancellations: maintainers. The server page:
  family or maintainers; a start: family or maintainers (checked in `control` on every request,
  with the server's state and the person's starts); the stop, the restart, the players, the
  settings, the backups page, a backup's download (checked in `view`), a backup now and a
  restore: maintainers.
- **The person** (`Remote-User`): its copies (gunicorn joins a header sent more than once with
  commas), each without the whitespace around it, must all be alike, and the name, after
  `@<USER_DOMAIN>` is taken off, must be of `[A-Za-z0-9._-]{1,64}`. Anything else is refused in
  every mode (403, "Your account name cannot be used here") but `/healthz`, the style and the
  icon, and described on stderr without the value (`refused: a Remote-User the portal cannot use:
  copies=… length=… classes=… comma=… space=… at=…`). `Remote-Name` (optional) is only shown:
  valid UTF-8, printable, at most 64 characters, else the name is shown.
- **Forms**: a token per form, person and hour (HMAC-SHA256 with the secret file, valid for
  the hour it was made and the 11 after); a POST with `Sec-Fetch-Site` other than
  `same-origin`/`none`, or an `Origin` other than the `Host`, is refused; forms must be `application/x-www-form-urlencoded` (uploads
  `multipart/form-data`) with an exact `Content-Length` (no chunked bodies), at most 4 KB.
- **Uploads**: read as they arrive (never whole in memory), the token before the file, the
  file's name from an allowlist (`[A-Za-z0-9][A-Za-z0-9 ._+-]{0,95}.mrpack`, no `..`), the size
  capped while reading and before (`Content-Length`), the disk's free space kept; then checked
  whole: a zip with `modrinth.index.json` (at most 16 MB) for the game `minecraft`, and every
  path in the zip and the index relative and inside it (no `..`, `/`, `\`, drive).
- **World uploads**: as packs' (streamed, the token before the file, the name from an allowlist,
  the size capped, the free space kept), at most `MAX_IMPORT_MB`; the parts chosen are kept only
  from the known ones (each field at most 64 bytes). The archive is never opened beyond its first
  bytes: the host checks it whole as untrusted (links, paths, sizes, its world's version).
- **Control requests** are small forms (at most 4 KB); every field is checked against an
  allowlist before it is written (the action by its path, a Minecraft name, a backup's name, the
  settings' values), and the host checks them again.
- **Deletions and downloads** take only a name the folder listing has (a regular file, no
  link, not hidden); no path is ever built from what a person sent. The server's pack, and any
  pack while the server's is not known, is never deleted.
- **Deadlines**: a form within 10 seconds, an upload within `UPLOAD_SECONDS` (a world's within
  `IMPORT_SECONDS`), a download within
  an hour, each socket read and write within 30 seconds; at most `MAX_CONNECTIONS` at once
  (gunicorn, one process with a thread each). The proxy sends the request line and headers whole.
- **Pages**: everything shown is escaped (Jinja's autoescape); a strict CSP (`default-src
  'none'`, the style the portal's own file, images from the portal, forms to the portal, no
  frames, no scripts, nothing inline), `nosniff`, `no-referrer`, `no-store`.
- **Files read** are capped (the request files 2 MB, the statuses 1 MB, an import's and a
  control request 4 KB, the icon 1 MB) and never
  followed through a link.
- **Process**: non-root (25565), read-only root, no capabilities needed, no access log (the
  people's names), no network egress.

## Deployment (HomeLab)

The `minecraft` role runs the five containers in its own Compose project, from the image this
repository's CI publishes, in place of File Browser and the two sign-up containers:

```yaml
x-portal: &portal
  image: git.ciepiela.org/dawid/minecraft-portal:0.4.0  # a release (Releases); :main follows main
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
      - /data/apps/minecraft/imports:/data/imports:ro
      - /data/apps/minecraft/import-status:/data/import-status:ro
      - /data/apps/minecraft/control-status:/data/control-status:ro
      - /data/apps/minecraft/world-backups:/data/backups:ro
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
  portal-imports:
    <<: *portal
    environment: {<<: *env, MODE: imports, MAX_IMPORT_MB: "4096"}
    volumes:
      - /opt/minecraft/portal.secret:/run/secrets/portal:ro
      - /data/apps/minecraft/imports:/data/imports
      - /data/apps/minecraft/import-status:/data/import-status:ro
    networks: {minecraft-portal-imports: {aliases: [homelab-minecraft-portal-imports]}}
  portal-control:
    <<: *portal
    environment: {<<: *env, MODE: control, STARTS_PER_HOUR: "3"}
    volumes:
      - /opt/minecraft/portal.secret:/run/secrets/portal:ro
      - /data/apps/minecraft/control:/data/control
      - /data/apps/minecraft/control-status:/data/control-status:ro
    networks: {minecraft-portal-control: {aliases: [homelab-minecraft-portal-control]}}
networks:      # each with the proxy alone, internal (no way out)
  minecraft-portal: {internal: true}
  minecraft-portal-decide: {internal: true}
  minecraft-portal-packs: {internal: true}
  minecraft-portal-imports: {internal: true}
  minecraft-portal-control: {internal: true}
```

The proxy's five routers as in [Routes](#routes), each through the forward authentication
that passes `Remote-User`, `Remote-Groups`, `Remote-Email` and `Remote-Name`; every container
gets `SIGN_OUT_URL` (Authelia's logout, `rd` the portal's address) and, with Authelia's users
named by mail, `USER_DOMAIN`; the uploads' routers need no body
limit below `MAX_UPLOAD_MB` and `MAX_IMPORT_MB`, and a read timeout of at least the upload's
time (`IMPORT_SECONDS` for a world). `view` also sets `MAX_IMPORT_MB` (the page says the
limit). `<data>/imports` belongs to the portal's user, `<data>/import-status` to the host (root,
0755, the file 0644); likewise `<data>/control` the portal's user's and `<data>/control-status` the
host's. `<data>/world-backups` stays the host's to write, readable by the portal's user (root,
group the portal's user, 2750, each backup 0640). The role copies the start page's icon (192 pixels) to
`<project>/branding/icon.png`. The secret is one file for all five (the tokens name their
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
