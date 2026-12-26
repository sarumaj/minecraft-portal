# minecraft-portal

The web portal of a family's Minecraft servers, at one address behind a reverse proxy with
forward authentication (Traefik and Authelia). The host reports its servers (`servers-status`,
[File contracts](#file-contracts)); each has its own pages under `/s/<id>/`:

- **`/` the public front page** (no sign-in): what the portal is, every active server with its
  title, address, state and the number of players online (never a name, an owner or a manager),
  how to join, each server's current modpack to download (`/p/<id>.mrpack`, no sign-in: one can
  install it before being let in), and Sign in (`/signin`, behind the proxy's sign-in, then
  `/servers`).
- **`/servers` the servers**: every server with its title, its address for the Minecraft client, its
  state, how many play, its owner, the person's role on it and its start; for the maintainers
  also a new server, the deleted ones and the lifecycle requests with the host's states.
- **`/new` a new server** (maintainers): its name (its id and address, for good), title, memory
  tier and the server whose modpack it starts with; closed with the reason at the limit (four
  servers) or when the host says the disk is too full.
- **`/deleted` the deleted servers** (maintainers): those in their grace period (14 days), with
  their purge date and their undeletion.
- **`/s/<id>/access` a server's access page** (its managers and the maintainers): its owner and
  managers; the maintainers grant and revoke its management, hand its ownership to another
  maintainer, change its memory tier and delete it (its name typed; neither for a server the
  host manages itself, `"kind": "role"`: a note says so); its managers change its title too.
- **`/s/<id>/` the server page**: the server's state (online, starting, sleeping, stopped,
  failed, being changed), who is online, its Minecraft version and modpack, its owner and
  managers, for everyone signed in; the players on its whitelist, its managers and the
  maintainers may start it while it does not run (sleeping, stopped, failed or its state not
  known: the Aternos model); while another server runs (one at a time) that one is named, and
  who may stop it for this one (its managers and the maintainers, anyone once it has been empty
  three minutes) gets "Stop it and start this one", the others when it will sleep; its managers
  and the maintainers also stop and restart it, give and take operator rights, kick, ban and
  pardon, and change a few safe settings.
- **`/s/<id>/packs` the modpack page**: the Modrinth modpack (`.mrpack`) the server runs, every
  uploaded pack with its size and date, downloads for the family; for the maintainers the upload
  of a new pack and the deletion of an old one (never the one the server runs).
- **`/s/<id>/join` the sign-up page**: a family member asks for a Minecraft name to be
  whitelisted on the server, their own or a friend's, and sees their requests' states; its
  managers and the maintainers also see the requests waiting and the recent decisions, and
  approve, deny or remove.
- **`/s/<id>/import` the world import page** (maintainers): a world from another Minecraft Java
  server, uploaded as its folder's or its backup's archive (`.zip`, `.tar.gz`), with what to bring
  besides the map (the players' data, the Nether and the End, the mods' data, the settings); the
  imports with the state the host reports, and the cancellation of one that waits. As often as
  wanted: each import replaces the world.
- **`/s/<id>/backups` the world backups page** (its managers and the maintainers): every world
  backup with its time, why it was made and its size, its download, its restore, and a backup
  now. The last backup before a deletion (`-final`): the maintainers alone.

The roles (per server, from the host's `servers-status` and the role's `people.json`):

| Role       | Who                                                                                                                  | May                                                                                                  |
|------------|----------------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------|
| maintainer | `MAINTAINER_GROUP` (the proxy's `Remote-Groups`)                                                                     | everything on every server                                                                           |
| owner      | the server's `owner`, while a maintainer (and in `people.json`'s maintainers)                                        | as a maintainer (shown on the pages; without one: "no owner, any maintainer")                        |
| manager    | one of the server's `managers`, while in `FAMILY_GROUP` (headers and `people.json`), the grant not in `stale_grants` | start, stop, restart, settings, players, sign-up decisions, backups, restores (no packs, no imports) |
| player     | `FAMILY_GROUP`                                                                                                       | see every server, download its packs, sign up; start it while on its whitelist                       |

A family member is on a server's whitelist when a sign-up of their own (`kind: self`) is
approved there (one of the server's instance, or one without an instance: main's of 0.4), or a Minecraft name `people.json` gives them is approved there or (main alone)
is one of the inventory's names (`RESERVED`).

It replaces the File Browser pack page and the sign-up page of the HomeLab's `minecraft` role.
The servers themselves are never touched: the host's own scripts read what the portal writes
(`minecraft-pack` puts a server on its newest pack, `minecraft-whitelist` lets the approved
names in and sends the mails, `minecraft-import` checks an uploaded world and puts it in place,
`minecraft-control` starts, stops and backs up a server, puts it to sleep when nobody plays,
and reports its state, `minecraft-servers` reports the servers).

Flask with Jinja templates under gunicorn (Python 3.14), no JavaScript, no external asset;
English only (`<html lang="en">`); light and dark (`prefers-color-scheme`), phone first, WCAG AA
contrast in both, no motion under `prefers-reduced-motion`. The look is Minecraft's own interface:
square pixel borders, bevelled buttons, grass and dirt bands, 8×8 pixel icons (inline SVG), a
status scene per server state, players as blocky faces; every destructive action (stop, restart,
ban, remove, delete, restore, an import's cancel) opens a confirmation first (`details`, no
script). Every page has the same frame: a skip link, the top bar (the icon and the site's name,
the pages, who is signed in and the sign-out link when `SIGN_OUT_URL` is set; Sign in on the
front page) and the footer (`minecraft-portal <version>`, who is signed in).

## Modes

One image, run as six containers, each with only the mounts it needs, so the one the family
reaches with every page view can never approve a name, change a pack, import a world, act on a
server or make or delete one:

| `MODE`    | Answers                                         | Writes                           | Role checked                                       |
|-----------|-------------------------------------------------|----------------------------------|----------------------------------------------------|
| `view`    | the pages, the downloads, the family's requests | `<id>/requests.json` only        | family (more for managers and maintainers)         |
| `decide`  | the sign-up decisions                           | `<id>/decisions.json` only       | the server's managers, maintainers                 |
| `packs`   | the maintainers' uploads and deletions          | the packs' `<id>` folders only   | maintainers                                        |
| `imports` | the maintainers' world uploads and cancels      | the imports' `<id>` folders only | maintainers                                        |
| `control` | the starts, the server controls                 | the control folder only          | whitelisted players' starts, managers, maintainers |
| `servers` | the servers' lifecycle (create, delete, …)      | the server-requests folder only  | maintainers (a title: managers too)                |

The privileged forms on the pages post to paths no page is at; the proxy sends those paths to
the writer containers, which answer with a redirect (303) back to the server's page. Every form
names its server and instance (`server`, `instance`: hidden fields; an upload's in its address's
query, `?server=<id>&instance=<32 hex>`, so they are checked before its body is read, and
again before its file is placed). A writer
takes a form only for a server the host lists as `active`, of the same instance (else
`stale_instance`: the server was deleted and made again since the page was shown), while the
portal is not read-only.

**Read-only**: with `READ_ONLY=1`, a `servers-status` older than five minutes, or none (see
`SERVERS`), every page says so and shows no form, and every writer answers `?m=read_only`
without writing. A `servers-status` or `people.json` of another contract version (`"v"`) is
answered 503 "update pending" on every page and form (the health check, the icon and the style
still answer).

## Routes

| Method | Path                                                                                                       | Mode      | What                                                                                                                             |
|--------|------------------------------------------------------------------------------------------------------------|-----------|----------------------------------------------------------------------------------------------------------------------------------|
| GET    | `/`                                                                                                        | `view`    | the public front page, for anybody: never reads the proxy's headers (Public front page)                                          |
| GET    | `/servers`                                                                                                 | `view`    | the servers (family, maintainers)                                                                                                |
| GET    | `/signin`                                                                                                  | `view`    | 303 to `/servers` (family, maintainers; behind the proxy's sign-in, which sends a visitor to sign in)                            |
| GET    | `/s?id=<id>`                                                                                               | `view`    | 303 to `/s/<id>/` (the header's server switcher, a GET form)                                                                     |
| GET    | `/s/<id>/`                                                                                                 | `view`    | the server page (family, maintainers)                                                                                            |
| GET    | `/s/<id>/packs`                                                                                            | `view`    | the modpack page (family, maintainers)                                                                                           |
| GET    | `/s/<id>/packs/<name>`                                                                                     | `view`    | a pack's download, as an attachment (family, maintainers)                                                                        |
| GET    | `/s/<id>/join`                                                                                             | `view`    | the sign-up page (family, maintainers)                                                                                           |
| POST   | `/join`                                                                                                    | `view`    | a request (family), then 303 to `/s/<id>/join`                                                                                   |
| GET    | `/s/<id>/import`                                                                                           | `view`    | the world import page (maintainers)                                                                                              |
| GET    | `/s/<id>/backups`                                                                                          | `view`    | the world backups page (managers, maintainers)                                                                                   |
| GET    | `/s/<id>/backups/<name>`                                                                                   | `view`    | a world backup's download, as an attachment (managers, maintainers)                                                              |
| GET    | `/p/<id>.mrpack`                                                                                           | `view`    | the server's current modpack, for anybody (no person; Public modpack)                                                            |
| GET    | `/s/<id>/access`                                                                                           | `view`    | the access page (managers, maintainers)                                                                                          |
| GET    | `/new`                                                                                                     | `view`    | the form for a new server (maintainers)                                                                                          |
| GET    | `/deleted`                                                                                                 | `view`    | the deleted servers in their grace period (maintainers)                                                                          |
| GET    | `/icon`, `/favicon.ico`                                                                                    | `view`    | the icon (the deployment's, else a neutral one)                                                                                  |
| GET    | `/static/portal.css`                                                                                       | `view`    | the pages' style (every page, also the writers' answers)                                                                         |
| GET    | `/static/fonts/PixelifySans.woff2`                                                                         | `view`    | the headings' font (`font/woff2`, cached for a year)                                                                             |
| GET    | `/server[?server=<id>]`, `/join`, `/join/admin`, `/import`, `/backups`, `/backups/<name>`, `/packs/<name>` | `view`    | 301 to main's page (`/s/main/…`; `/server?server=<id>` that server's): the addresses of 0.4, kept for good                       |
| GET    | `/files[/…]`, `/download[/…]`                                                                              | `view`    | 301 to `/s/main/packs` (File Browser's and the old download page's)                                                              |
| POST   | `/join/decide`                                                                                             | `decide`  | a decision (managers, maintainers), then 303 to `/s/<id>/join`                                                                   |
| POST   | `/packs/upload?server=<id>&instance=<hex>`                                                                 | `packs`   | an upload (maintainers), then 303 to `/s/<id>/packs`                                                                             |
| POST   | `/packs/delete`                                                                                            | `packs`   | a deletion (maintainers), then 303 to `/s/<id>/packs`                                                                            |
| POST   | `/import/upload?server=<id>&instance=<hex>`                                                                | `imports` | a world's archive (maintainers), then 303 to `/s/<id>/import`                                                                    |
| POST   | `/import/cancel`                                                                                           | `imports` | a waiting import cancelled (maintainers), then 303 back                                                                          |
| POST   | `/server/start` (`replace_server`, `replace_instance`)                                                     | `control` | a start that stops the server that runs first (its managers, maintainers; anyone once it has been empty `REPLACE_EMPTY_MINUTES`) |
| POST   | `/server/start`                                                                                            | `control` | a start (whitelisted players, managers, maintainers), then 303 to `/s/<id>/`                                                     |
| POST   | `/server/stop`, `/restart`                                                                                 | `control` | a stop, a restart (managers, maintainers), then 303 to `/s/<id>/`                                                                |
| POST   | `/server/players`                                                                                          | `control` | op, deop, kick, ban, pardon (managers, maintainers), then 303 back                                                               |
| POST   | `/server/settings`                                                                                         | `control` | the settings (managers, maintainers), then 303 to `/s/<id>/`                                                                     |
| POST   | `/backups/create`, `/restore`                                                                              | `control` | a backup now, a restore (managers, maintainers), then 303 back                                                                   |
| POST   | `/servers/create`, `/servers/undelete`                                                                     | `servers` | a new server, an undeletion (maintainers), then 303 to `/servers`, `/deleted`                                                    |
| POST   | `/servers/delete`                                                                                          | `servers` | a deletion, its name typed (maintainers), then 303 to `/servers`                                                                 |
| POST   | `/servers/grant`, `/revoke`, `/transfer`, `/tier`                                                          | `servers` | a server's managers, owner, tier (maintainers), then 303 to `/s/<id>/access`                                                     |
| POST   | `/servers/title`                                                                                           | `servers` | a server's title (managers, maintainers), then 303 to `/s/<id>/access`                                                           |
| GET    | the writers' paths above                                                                                   | any       | 303 to main's page                                                                                                               |
| GET    | `/healthz`                                                                                                 | any       | `ok` (the image's health check)                                                                                                  |

Every other path is 404 in every mode (also `/s/<id>/…` of a server the host does not list), and
each mode answers 404 for the others' routes. A form's answer names a fixed message (`?m=<key>`);
nothing a person typed is ever reflected. A lifecycle request's answer also names the request's
id (`&r=<id>`, the one the portal wrote): the page it leads to (`/servers`, `/deleted`, the
access page) shows the host's answer from `servers-status`'s `requests`, waiting, under way, done,
or not done with the reason's fixed text (`not_allowed`, …); its message says only that it was
requested, never that it is done.

The proxy's routes, all behind the same forward authentication (which must pass
`Remote-User`, `Remote-Groups` and `Remote-Email`, optionally `Remote-Name`, and strip the
client's copies), are those of 0.4 (the uploads' query does not change a `Path` rule) and, from
0.7.0, the servers mode's eight paths:

| Rule                                                                                        | Container |
|---------------------------------------------------------------------------------------------|-----------|
| `` Host(…) && Path(`/join/decide`) ``                                                       | `decide`  |
| `` Host(…) && (Path(`/packs/upload`) \|\| Path(`/packs/delete`)) ``                         | `packs`   |
| `` Host(…) && (Path(`/import/upload`) \|\| Path(`/import/cancel`)) ``                       | `imports` |
| `` Host(…) && (Path(`/server/start`) \|\| … \|\| Path(`/backups/restore`)) `` (the 7 paths) | `control` |
| `` Host(…) && (Path(`/servers/create`) \|\| … \|\| Path(`/servers/title`)) `` (the 8 paths) | `servers` |
| `` Host(…) ``                                                                               | `view`    |

### Public front page

The owner's decision (2026-12-24): `/` opens without sign-in. It shows the active servers'
titles, addresses, states and player counts, how to join and Sign in, and nothing about people:
no player's, owner's or manager's name. It answers the same for everybody: on the open paths
(`/`, the style, the font, the icon, `/favicon.ico`, `/healthz`) the portal never reads
`Remote-*` (a visitor's forged headers there change nothing), so the page is made at most once
every 15 seconds for everyone (`Cache-Control: public, max-age=15`), and answers at most 60
requests a minute per client (the proxy's `X-Real-Ip`, else the peer; then 429 with
`Retry-After: 60`). Every other route needs a person exactly as before (403 without one; the old
addresses and a writer's path's GET still redirect, showing nothing).

A signed-in member's start page is `/servers`; Sign in (`/signin`) goes through the proxy's
sign-in and on to `/servers`. `/` itself is served without the proxy's sign-in, so it never sees
who is signed in.

**The proxy's route for it (HomeLab contract)**: these exact paths, and nothing broader, may
reach `view` without the forward authentication:

| Path                               | What                  |
|------------------------------------|-----------------------|
| `/`                                | the front page        |
| `/static/portal.css`               | its style             |
| `/static/fonts/PixelifySans.woff2` | its font              |
| `/icon`                            | the icon (brand, tab) |
| `/favicon.ico`                     | the icon (browsers)   |

- Exact `Path` rules only (but the public modpack's one `PathRegexp`, below): no
  `PathPrefix(`/static`)`, no other path
  (`/signin`, `/servers`, `/s/…`, `/join` and every writer's path stay behind the forward
  authentication). `/healthz` needs no route (the container's own health check).
- The route must **strip every client-sent `Remote-*` header** (`Remote-User`, `Remote-Groups`,
  `Remote-Email`, `Remote-Name`) before `view`: the portal does not read them on these paths,
  but the contract keeps a forged identity from ever reaching it without the sign-in.
- GET and HEAD only (the portal answers 405 to anything else anyway), and a per-client rate limit
  at the proxy (the portal's own limit is a fallback). The portal's limit keys on `X-Real-Ip`,
  which Traefik sets to the address it was reached from (replacing a visitor's copy: the
  entry point must not trust forwarded headers from the internet), and `view` stays reachable by
  the proxy alone (its internal network); a value that is no IP address counts as the peer.
- **What becomes public**: each active server's `title` and `address` from `servers-status`,
  its state and its player count. Titles and addresses must therefore name no person (no
  "Anna's world"); the owner and managers stay on the signed-in pages.

With Traefik (the `minecraft` role's dynamic configuration), next to the writers' routers above:

```yaml
http:
  middlewares:
    homelab-minecraft-public-headers:
      headers:
        customRequestHeaders:       # an empty value removes the visitor's header
          Remote-User: ""
          Remote-Groups: ""
          Remote-Email: ""
          Remote-Name: ""
    homelab-minecraft-public-limit:
      rateLimit: {average: 2, period: 1s, burst: 30}   # per client address
  routers:
    homelab-minecraft-public:
      entryPoints: [https]
      rule: >-
        Host(`<minecraft_domain>`) && (Method(`GET`) || Method(`HEAD`)) && (Path(`/`)
        || Path(`/static/portal.css`) || Path(`/static/fonts/PixelifySans.woff2`)
        || Path(`/icon`) || Path(`/favicon.ico`))
      middlewares: [homelab-minecraft-public-headers, homelab-minecraft-public-limit]
      service: homelab-minecraft-portal
      tls: {certresolver: letsencrypt}
```

Its rule is longer than the `view` router's `Host(…)` and so wins by Traefik's default priority
(set `priority` explicitly if the routers get priorities). Without this router everything keeps
working behind the sign-in: `/` then shows the front page to the signed-in too.

### Public modpack

The owner's decision (2026-12-25): a server's current modpack downloads without sign-in, so who
wants to join can install it first. **`GET`/`HEAD /p/<id>.mrpack`**, the path matching exactly

```text
^/p/[a-z0-9][a-z0-9-]{0,31}\.mrpack$
```

serves the pack an **active** server runs (`CURRENT.txt`'s `The server runs <name>`), the upload
of exactly that name its packs folder lists (a regular file, never through a link), while
`servers-status` is fresh (missing or older than five minutes: 404, and no button), as an attachment under its own
name (`Content-Disposition`, `application/x-modrinth-modpack+zip`, `Cache-Control: public,
max-age=300`). Anything else is 404: an unknown server, one not `active`, no pack or one not
known yet, a current pack no longer listed, any other path. Never another upload, a backup or
a world. Like the front page it never reads `Remote-*` (forged headers change nothing, an unusable
`Remote-User` is no refusal there), names nobody, and answers at most 20 downloads a minute per
client (`X-Real-Ip`; then 429). The front page has a "Download the modpack" button on each server
with a current pack.

**The proxy's route for it (HomeLab contract)**: one more router to `view` without the forward
authentication, with the same header-stripping and rate-limit middlewares as the front page's:

```yaml
    homelab-minecraft-public-pack:
      entryPoints: [https]
      rule: >-
        Host(`<minecraft_domain>`) && (Method(`GET`) || Method(`HEAD`))
        && PathRegexp(`^/p/[a-z0-9][a-z0-9-]{0,31}\.mrpack$`)
      middlewares: [homelab-minecraft-public-headers, homelab-minecraft-public-limit]
      service: homelab-minecraft-portal
      tls: {certresolver: letsencrypt}
```

Without it the download works behind the sign-in (the portal answers it the same either way).

## Mounts

The container paths are the defaults of the environment below; the HomeLab paths are the role's
(`minecraft_data_dir` = `<data>` = `/data/apps/minecraft`, `minecraft_project_dir` = `<project>` =
`/opt/minecraft`). Each per-function folder holds a folder per server (`<folder>/<id>/`: layout
v2), which the host makes (root-owned parents, 0755; the `<id>` folders the portal writes belong
to its user); the portal never makes, renames or removes a server's folder, and builds a path
only from a server id the host lists.

| Container path          | HomeLab path                    | `view` | `decide` | `packs` | `imports` | `control` | `servers` |
|-------------------------|---------------------------------|--------|----------|---------|-----------|-----------|-----------|
| `/run/secrets/portal`   | the form secret (a file)        | ro     | ro       | ro      | ro        | ro        | ro        |
| `/data/servers-status`  | `<data>/servers-status`         | ro     | ro       | ro      | ro        | ro        | ro        |
| `/data/people`          | `<project>/people` (a folder)   | ro     | ro       | –       | –         | ro        | ro        |
| `/data/requests`        | `<data>/signup`                 | **rw** | ro       | –       | –         | ro        | –         |
| `/data/decisions`       | `<data>/signup-decisions`       | ro     | **rw**   | –       | –         | ro        | –         |
| `/data/status`          | `<data>/signup-status`          | ro     | –        | –       | –         | –         | –         |
| `/data/packs`           | `<data>/packs`                  | ro     | –        | **rw**  | –         | –         | –         |
| `/data/applied`         | `<data>/applied` (optional)     | ro     | –        | –       | –         | –         | –         |
| `/data/imports`         | `<data>/imports`                | ro     | –        | –       | **rw**    | –         | –         |
| `/data/import-status`   | `<data>/import-status`          | ro     | –        | –       | ro        | –         | –         |
| `/data/control`         | `<data>/control` (flat)         | –      | –        | –       | –         | **rw**    | –         |
| `/data/control-status`  | `<data>/control-status` (flat)  | ro     | –        | –       | –         | ro        | –         |
| `/data/backups`         | `<data>/world-backups`          | ro     | –        | –       | –         | –         | –         |
| `/branding`             | `<project>/branding`            | ro     | –        | –       | –         | –         | –         |
| `/data/server-requests` | `<data>/server-requests` (flat) | –      | –        | –       | –         | –         | **rw**    |

**rw** means the mode writes inside the servers' folders (`<data>/signup/<id>/`, …), never the
parent. Every mode reads `servers-status` (which servers there are, their instances, owners and
managers, whether the portal may write, and for `servers` the limits, the deleted servers and
the lifecycle requests' states); `view`, `decide`, `control` and `servers` read `people.json`
(the managers' and owners' groups, and for `servers` whom a grant or transfer may name; packs
and imports are the maintainers' alone, by the headers). `servers` writes only the flat
`server-requests` folder (25565, 0750), like `control` its own.
`decide` reads the requests (to decide on what the page showed); `control` reads the sign-ups
(who is on a server's whitelist, owner decision 4); `packs` reads `CURRENT.txt` in the server's
packs folder (to never delete the server's pack); `imports` reads the host's status (to cancel
only an import that waits, and to count those not finished); `control` reads the host's control
status (to start only a server that does not run, and to count the requests not finished). The
statuses are the host's alone, in folders of their own that no container writes: none can report
an import done or a server online. `view` reads the world backups for their download (the host
makes them readable by the portal's user). `people.json` is mounted as its folder, so the
role's atomic replace of the file is seen without a restart. The folders a mode writes must
belong to the user it runs as (the role's `minecraft_uid`, 25565, the image's default).
The root file system can be read-only (`read_only: true`); nothing else is written, no `/tmp`
needed (gunicorn's worker heartbeat goes to `/dev/shm`, the tmpfs every container has). No network egress is needed: each container joins a network with the proxy alone.

## Environment

| Variable                | Default                            | What                                                                                                            |
|-------------------------|------------------------------------|-----------------------------------------------------------------------------------------------------------------|
| `MODE`                  | `view`                             | `view`, `decide`, `packs`, `imports`, `control` or `servers`                                                    |
| `SECRET_FILE`           | `/run/secrets/portal`              | the form secret, at least 32 characters, the same for all six                                                   |
| `SERVERS_STATUS_FILE`   | `/data/servers-status/status.json` | `minecraft-servers`' status: the servers, their instances and roles                                             |
| `PEOPLE_FILE`           | `/data/people/people.json`         | the role's people: their groups (and Minecraft names)                                                           |
| `REQUESTS_DIR`          | `/data/requests`                   | the requests, `<id>/requests.json` (`view` writes)                                                              |
| `DECISIONS_DIR`         | `/data/decisions`                  | the decisions, `<id>/decisions.json` (`decide` writes)                                                          |
| `SIGNUP_STATUS_DIR`     | `/data/status`                     | `minecraft-whitelist`'s status, `<id>/status.json`: the names' accounts                                         |
| `PACKS_DIR`             | `/data/packs`                      | the uploaded packs and `CURRENT.txt`, in `<id>/`                                                                |
| `APPLIED_DIR`           | (none)                             | `minecraft-pack`'s applied folders, `<id>/.failed`                                                              |
| `IMPORTS_DIR`           | `/data/imports`                    | the world archives and their requests, in `<id>/` (`imports` writes)                                            |
| `IMPORT_STATUS_DIR`     | `/data/import-status`              | `minecraft-import`'s status, `<id>/status.json`: each import's state                                            |
| `CONTROL_DIR`           | `/data/control`                    | the control requests of every server (`control` writes)                                                         |
| `CONTROL_STATUS_FILE`   | `/data/control-status/status.json` | `minecraft-control`'s status: the servers, players, requests                                                    |
| `BACKUPS_DIR`           | `/data/backups`                    | the world backups, in `<id>/` (`view` lists and serves them)                                                    |
| `SERVER_REQUESTS_DIR`   | `/data/server-requests`            | the lifecycle requests of every server (`servers` writes)                                                       |
| `RESERVED_SERVERS`      | (none)                             | names no new server may take besides the built-in ones (the role's `minecraft_reserved_names`), comma-separated |
| `REPLACE_EMPTY_MINUTES` | `3`                                | how long the running server must have been empty before anyone may stop it for another (`control`, `view`)      |
| `STARTS_PER_HOUR`       | `3`                                | starts a person may ask for an hour (each server's apart)                                                       |
| `READ_ONLY`             | `0`                                | `1`: every page read-only, no form taken (maintenance, the migration)                                           |
| `SERVERS`               | `main`                             | the servers shown (read-only) while `servers-status` is missing; goes in step F                                 |
| `BRANDING_DIR`          | `/branding`                        | the icon: `icon.png`, `icon.svg` or `favicon.ico`, the first there                                              |
| `FAMILY_GROUP`          | `family`                           | the group that uses the portal and asks                                                                         |
| `MAINTAINER_GROUP`      | `maintainers`                      | the group that runs every server                                                                                |
| `RESERVED`              | (none)                             | names always let in on main (the inventory's), comma-separated                                                  |
| `MAX_FRIENDS`           | `3`                                | pending requests for friends a person may have (per server)                                                     |
| `MAX_PER_DAY`           | `5`                                | requests a person may make a day (per server)                                                                   |
| `MAX_UPLOAD_MB`         | `256`                              | a pack's largest size (MB, 10^6 bytes)                                                                          |
| `MIN_FREE_MB`           | `512`                              | the space an upload must leave free on its folder's disk                                                        |
| `UPLOAD_SECONDS`        | `1800`                             | the time an upload may take                                                                                     |
| `MAX_IMPORT_MB`         | `4096`                             | a world's archive's largest size (MB, 10^6 bytes)                                                               |
| `IMPORT_SECONDS`        | `7200`                             | the time a world's upload may take                                                                              |
| `MAX_CONNECTIONS`       | `32`                               | connections served at once (more wait in the queue)                                                             |
| `PORT`                  | `8080`                             | the port                                                                                                        |
| `TITLE`                 | `Minecraft`                        | the name in the header and the tab                                                                              |
| `SIGN_OUT_URL`          | (none: no link)                    | the header's sign-out link, an `https://` address (see below)                                                   |
| `USER_DOMAIN`           | (none)                             | a `Remote-User` of `<name>@<USER_DOMAIN>` is `<name>` (see below)                                               |

A wrong setting stops the container at its start (exit 2, the reason on stderr), also one of
0.4's single-server files (`REQUESTS_FILE`, `DECISIONS_FILE`, `STATUS_FILE`,
`IMPORT_STATUS_FILE`: replaced by the folders above).

`SIGN_OUT_URL` is a plain link (GET), at most 2048 printable ASCII characters without spaces;
for Authelia its logout with the way back, URL-encoded:
`https://<authelia>/logout?rd=https%3A%2F%2F<portal host>%2F`. `USER_DOMAIN` is for an
Authelia whose users are mail addresses: the name the portal keeps (tokens, `by`,
`requested_by`) is the part before `@<USER_DOMAIN>`; any other address is refused.

## File contracts

The host's two files the portal reads first, both versioned: `"v": 1` is the version this release
reads; another one is answered 503 "update pending" (the role pins the release that matches).
Fields may be added within a version.

**`servers-status/status.json`** (`minecraft-servers`', read only, at most 1 MB): the servers,
read on every request. The portal reads these fields and ignores the others (`aliases`,
`created`, `disk_bytes`, … are the host's, for later releases):

```json
{"v": 1, "updated": "2026-12-24T10:16:02Z",
 "limits": {"max_existing": 4, "existing": 2, "grace_days": 14,
            "tiers": {"small": {}, "medium": {}, "large": {"enabled": false}},
            "free_bytes": 21000000000, "create_needs_bytes": 24000000000},
 "running": {"server": "main", "instance": "<32 hex>", "players": 2, "empty_since": "<time>|null"},
 "servers": {"main": {"instance": "<32 hex>", "title": "Minecraft",
                      "address": "main.minecraft.example.org", "kind": "role|panel",
                      "state": "creating|active|deleting|failed",
                      "tier": "medium", "owner": "<person>", "managers": ["<person>"],
                      "stale_grants": ["<person>"]}},
 "deleted": {"<32 hex instance>": {"server": "old", "deleted": "<time>", "purge_after": "<time>"}},
 "requests": {"<request id>": {"action": "create", "server": "creative", "by": "<person>",
                               "state": "queued|running|done|failed", "message": "<key>", "updated": "<time>"}}}
```

**Optional, for self-service (0.7.0, HomeLab step D):** `limits`, `running.players`,
`running.empty_since`, `deleted` and `requests`. Without them every page still works: the limits
are four servers, the tiers `small` and `medium`, no disk figures (`limits.existing` missing:
the servers `creating` or `active` are counted); nobody but the running server's managers and
the maintainers may stop it for another (its player count then from the control status); no
deleted server and no request state is shown. `limits.tiers` lists the tiers a server may take
(those without `"enabled": false`); a create is refused (and `/new` closed) while
`free_bytes < create_needs_bytes` or `existing` reaches `max_existing`. `deleted` is keyed by the
deleted instance (32 hex), `server` a server id; `requests` by request id, each `action` one of
the eight below and `message` one of `waiting`, `running`, `done`, `bad_request`,
`bad_version`, `stale_instance`, `replayed`, `name_taken`, `name_reserved`, `limit_existing`,
`limit_grace`, `no_space`, `panel_failed`, `isolation_failed`, `rolled_back`, `not_found`,
`grace_over`, `not_allowed`, `busy`, `error` (fixed texts; another key a generic one). A request
without a state counts as waiting.

A server's id matches `[a-z0-9][a-z0-9-]{0,31}` (the host's own rule is stricter), its
`instance` 32 hex digits (one per creation: a new server under an old name has a new one); an
entry without both, or with another `state`, is left out. `title` is 1 to 40 letters, digits,
spaces and `.,!?'()+&:-` (else the id is shown); `address` a host name; `owner`, `managers` and
`stale_grants` people's names (`[A-Za-z0-9._-]{1,64}`). `kind` says who keeps the server: `role`
the host itself, by its own configuration (it never deletes such a server and does not change its
tier on request: `not_allowed`), so the portal offers neither and refuses both before writing
(`host_managed`); `panel` (or any other value) a self-service server. Without `kind` (a host
before it reported it) `main` counts as the host's own and every other server as self-service.
`running` names the server that runs (or
is `null`). `main` is listed first, the others in the file's order. `updated` older than five
minutes (the host's job may be stuck) makes the portal read-only; while the file is missing, the
portal shows the servers of `SERVERS` read-only (the window before the host's first status;
removed in step F).

**`people/people.json`** (the role's, read only, at most 1 MB; optional: while it is missing the
proxy's groups alone decide):

```json
{"v": 1, "people": {"<person>": {"groups": ["family", "maintainers"], "minecraft": ["<Minecraft name>"]}}}
```

`groups` decide, with the proxy's headers, whether a server's `owner` still owns it (in
`MAINTAINER_GROUP`) and a manager still manages it (in `FAMILY_GROUP`); a person missing from the
file holds no grant. `minecraft` (optional, at most 20) are the person's Minecraft names: one
approved on a server's whitelist (or, on main, one of `RESERVED`) lets them start it.

Every other file is one of a server's, in its folder of each per-function folder (`<id>/`); the
files are those of 0.4 (the old sign-up page's and File Browser's), and everything the portal
writes for a server names its instance (an added field the host's readers of 0.4 pass over).

**`<id>/requests.json`** (written by `view` alone, mode 0640, beside it `.requests.json.lock`): a
JSON list, one object per request, appended:

```json
{"id": "<16 hex>", "name": "<Minecraft name>", "kind": "self|friend", "note": "<≤200 chars>",
 "requested_by": "<Remote-User>", "requested_by_email": "<Remote-Email>", "created": "2026-12-14T10:00:00Z",
 "instance": "<the server's, 32 hex>"}
```

The note is a friend's alone: the form shows it only while "For a friend" is chosen (CSS), and a
request for oneself is written with `"note": ""` whatever was sent.

The inventory's names (`RESERVED`) are taken on main alone (owner decision 3): on another
server they may be asked for.

**`<id>/decisions.json`** (written by `decide` alone): a JSON list of
`{"id", "name", "action": "approve|deny|remove", "by", "at", "instance"}`. A request's state is its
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

**`signup-status/<id>/status.json`** (the host's, read only): `{"accounts": {"<name, lower case>": "<32 hex>"}}`.

**A server's packs folder** (`packs/<id>/`): `.mrpack` files and `CURRENT.txt`, which `minecraft-pack` writes (`The
server runs <name>` or `The server has no modpack yet`); the server runs the newest valid pack
by modification time. An upload is written as `.incoming-<16 hex>.mrpack` (hidden, so
`minecraft-pack` passes over it, and `.mrpack`, so its tidy-up leaves it), checked whole, then
linked to its name (never over another file, nor one differing only in case) and so appears at
once and complete. Leftovers of a broken-off upload are removed after a day. **`applied/<id>/.failed`**
(optional): the server's copy's name of the pack it did not become healthy with; shown as
*failed* when readable.

**A server's imports folder** (`imports/<id>/`, written by `imports` alone, read by the host's
`minecraft-import`, files 0640): per import, with `<id>` its UTC time and 8 random hex digits
(`20261224T101500Z-0123abcd`):

- `<id>.zip` or `<id>.tar.gz`: the archive as uploaded. Written as `.incoming-<16 hex>` (hidden:
  the host passes over it), its first bytes checked to be a zip's (`PK\x03\x04`) or a gzip's
  (`\x1f\x8b\x08`) as its name says, then linked to its name (never over another file).
- `<id>.json`: the request, written once the archive is in place (the host takes an import only
  with both; a request that cannot be written takes its archive away):

  ```json
  {"id": "<id>", "server": "<server id>", "instance": "<32 hex>",
   "archive": "<id>.zip", "format": "zip|tar.gz", "name": "<the upload's name>",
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

At most three imports of a server may be unfinished (no state, `queued` or `running`) when another is
uploaded. Leftovers of a broken-off upload are removed after a day (incoming files, and an
archive whose request was never written); everything else in the folder is the host's to remove
(it keeps the last few). Each writer serialises its own uploads only: when `packs` and `imports`
share a disk, `MIN_FREE_MB` is headroom for one upload of each at once.

**`import-status/<id>/status.json`** (the host's, read only, at most 1 MB):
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
{"id": "<id>", "server": "main", "instance": "<32 hex>",
 "action": "start|stop|restart|backup|restore|op|deop|kick|ban|pardon|settings",
 "by": "<Remote-User>", "created": "2026-12-24T10:15:00Z",
 "player": "<Minecraft name, op|deop|kick|ban|pardon>",
 "backup": "<a name in the backups folder, restore>",
 "settings": {"difficulty": "peaceful|easy|normal|hard", "gamemode": "survival|creative|adventure",
              "pvp": "true|false", "view_distance": "3…32", "simulation_distance": "3…32",
              "max_players": "1…100"}}
```

`server` is the server the request is for, an `active` one of `servers-status`, and `instance`
its instance there (the form's, checked against the status: the host refuses another one,
`stale_instance`). `player` matches `[A-Za-z0-9_]{3,16}`; `backup` `[A-Za-z0-9][A-Za-z0-9 ._+()-]{0,200}\.tar\.gz`
(no `..`; a `-final` one only a maintainer's); `settings` holds those a manager or maintainer changed (any of the six, never one the status
says the deployment sets, nor one left as the page showed it, so a page shown before another
maintainer's change does not undo it), each one of its values. A start is written only while the status
says the server neither runs nor is being changed (`online`, `starting`, `busy`), the person may
start it (a maintainer, its manager, or on its whitelist), no start waits already for that server, and the person asked fewer than `STARTS_PER_HOUR` times in the last hour
(each server's starts apart) (counted from
the files: the host keeps finished requests' files a day). At most ten requests may be
unfinished (no state, `queued` or `running`). The checks and the write hold the folder's lock
(`flock` on the folder), so two requests at once cannot both pass them; a `Remote-User` that is
no person's name of `[A-Za-z0-9._-]{1,64}` is refused before (Security, Who). The host treats every request as untrusted (its
checks are its own) and does the work; nothing a person typed is ever sent to the server's
console but a checked Minecraft name. Leftovers of a broken-off write are removed after a day.

A **start that replaces** another server adds `"replace": {"server": "<id>", "instance": "<32 hex>"}`
to `{"action": "start", …}`: the server `servers-status` says runs (`running`), of its instance
there. The portal writes it only when the person may stop that server (its managers and the
maintainers, by the headers and `people.json`; anyone else once `running.players` is 0 and
`running.empty_since` is at least `REPLACE_EMPTY_MINUTES` old), and refuses a start while another
server runs without it (`other_running`) or when the rule does not allow it (`replace_refused`).
The host checks it all again under its slot lock (design section 8); without `running` in the
status a start is written as before.

**The server-requests folder** (`server-requests/`, flat, written by `servers` alone, read by the
host's `minecraft-servers`, files 0640): one request per lifecycle action, `<id>.json` with `<id>`
its UTC time and 8 random hex digits (`20261224T101500Z-0123abcd`, as a control request's),
written under a hidden name (`.incoming-<16 hex>.json`, which the host passes over) and linked
into place whole, never over another file; at most 4 KB:

```json
{"v": 1, "id": "<id>", "action": "<action>", "by": "<Remote-User>", "created": "2026-12-24T10:15:00Z",
 "server": "<server id>", "...": "the action's fields below"}
```

| `action`   | Fields besides `v`, `id`, `action`, `by`, `created`                           | Who (the portal's check)           |
|------------|-------------------------------------------------------------------------------|------------------------------------|
| `create`   | `server`, `title`, `tier`, optional `pack_from` + `pack_from_instance` (both) | maintainers                        |
| `delete`   | `server`, `instance`, `confirm` (equal to `server`)                           | maintainers                        |
| `undelete` | `server`, `instance` (the deleted one's)                                      | maintainers                        |
| `grant`    | `server`, `instance`, `person` (in `people.json`'s family, no manager yet)    | maintainers                        |
| `revoke`   | `server`, `instance`, `person` (one of its `managers` or `stale_grants`)      | maintainers                        |
| `transfer` | `server`, `instance`, `person` (in `people.json`'s maintainers, not owner)    | maintainers                        |
| `tier`     | `server`, `instance`, `tier` (one of `limits.tiers`, not its own)             | maintainers                        |
| `title`    | `server`, `instance`, `title` (not its own)                                   | maintainers, the server's managers |

No other field is ever written, every one a string. `by` is the person (`[A-Za-z0-9._-]{1,64}`);
`created` a UTC time; `instance` and `pack_from_instance` 32 hex digits, those `servers-status`
lists for `server` and `pack_from` (an `active` server; `delete` also a `failed` one; for
`undelete` the instance under `deleted`). A **new server's name** (`create`'s `server`) is
`^[a-z][a-z0-9-]{1,18}[a-z0-9]$` without `--` (3 to 20 characters, a DNS label), not one of the
reserved names (`www`, `mail`, `api`, `admin`, `portal`, `proxy`, `velocity`, `apps`,
`minecraft`, `status`, `voice`, `map`, `files`, `server`, `servers`, `new`, `create`, `deleted`,
`static`, `s`, `try`, `default`, `config`, plus `RESERVED_SERVERS`), nor a listed server's, a
deleted one's in its grace period, or one a waiting `create` or `undelete` asks for. `title` is 1
to 40 letters, digits, spaces and `.,!?'()+&:-` (Unicode letters and digits; no `$`, `%`, `§`,
`"`, backslash or control character), trimmed; `tier` `[a-z][a-z0-9-]{0,15}`; `person` a person's
name. A creation or undeletion is refused when the servers `creating` or `active` plus the
waiting creations and undeletions reach `limits.max_existing`, a creation also while the host
says the disk is too full. There is no purge: a deleted server waits its grace period.

At most five requests may be unfinished (no state, `queued` or `running`, by `servers-status`'s
`requests`), and the same one (action, server, person) only once. The checks and the write hold
the folder's lock (`flock` on the folder). Leftovers of a broken-off write are removed after a
day; the finished files are the host's to remove (a day after, as `control`'s). The host treats
every request as untrusted: it checks the version, the fields, the name rules and the reserved
names again, `by`'s rights against `people.json` and its registry, the instance
(`stale_instance`), replays (`replayed`: an id seen, or `created` older than a day or in the
future), and reports the outcome under `requests`.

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

One entry per server id (each host job writes its own under the status file's lock); an entry
may name its `instance` (32 hex): one naming another instance than `servers-status`'s is shown
as not known. `/s/<id>/` shows the server's entry.

`sleep_minutes` 0: the server never sleeps. `ops` are the portal's operators (a maintainer may
take them back), `inventory_ops` the deployment's (shown, not changed). `values` are the settings
as they apply (the deployment's over the portal's over an imported server's), `locked` those the
deployment sets. Every field is checked (names, versions, the known values); a status older than
five minutes is shown as old. The page shows fixed texts for the message keys it knows
(`waiting`, `running`, `done`, `next_start`, `already_running`, `not_running`, `rate_limited`,
`no_pack`, `start_failed`, `stop_failed`, `unknown_backup`, `bad_backup`, `too_new`, `no_space`,
`unhealthy`, `rollback_failed`, `locked`, `inventory_op`, `bad_request`, `error`, and for several
servers `other_running`, `replace_refused`, `waiting_slot`, `not_routed`, `stale_instance`,
`not_allowed`), a generic text for another.

**A server's backups folder** (`world-backups/<id>/`, the host's, read only): the world backups, `*.tar.gz` of the names above
(hidden files, links and folders left out). The time is the one in the name
(`<YYYY-MM-DDTHHMMSSZ>-…`), else the file's; why it was made by its name: `-before-<pack>`
(a modpack switch), `-before-import-<id>`, `-before-restore`, `-manual`, `-replaced` (a restore
by hand), `-final` (the last before the server's deletion: listed, served and restored for the
maintainers alone), else other.

## Security

- **Who**: every request's groups and role on the server are checked by the mode itself
  (`Remote-User` and `Remote-Groups`, which only the proxy can set: each container is on a
  network with the proxy alone; the server's owner and managers from `servers-status`, their
  groups from `people.json` too). Pages and downloads: family or maintainers. A request:
  family. Uploads, deletions, the import page, world uploads and cancellations: maintainers.
  Decisions: the server's managers and the maintainers. The server page: family or
  maintainers; a start: the server's whitelisted players, its managers and the maintainers
  (checked in `control` on every request, with the server's state, its sign-ups and the
  person's starts); the stop, the restart, the players, the settings, the backups page, a
  backup's download (checked in `view`), a backup now and a restore: the server's managers and
  the maintainers (a `-final` backup: the maintainers alone).
- **Self-service** (`servers`): the maintainers alone make, delete, undelete, grant, revoke,
  transfer and change a tier (a title: the server's managers too), checked by the headers and
  `people.json` in the mode itself (a maintainer must be one in both, while `people.json` is
  there, so an old session of a former maintainer changes nothing); every field is checked against an allowlist (the name rule
  and the reserved names, the title's characters, a tier the host offers, a person the page
  offers, the instances of `servers-status`) and the request is written whole with no other
  field; nothing typed is reflected (`?m=<key>`). The host checks it all again; a deletion
  needs the name typed and is undone for 14 days (no purge from the portal).
- **Servers**: a form names its server and instance; a writer takes it only for a server
  `servers-status` lists as `active`, of that instance, while the status is fresh and
  `READ_ONLY` is off. No path is made of what a person sent: a server's folders are built from
  a listed server's id (`[a-z0-9-]`), never made or replaced by the portal.
- **The person** (`Remote-User`): its copies (gunicorn joins a header sent more than once with
  commas), each without the whitespace around it, must all be alike, and the name, after
  `@<USER_DOMAIN>` is taken off, must be of `[A-Za-z0-9._-]{1,64}`. Anything else is refused in
  every mode (403, "Your account name cannot be used here") but the open paths (the front page,
  `/healthz`, the style, its font and the icon, which never read it), and described on stderr without the value (`refused: a Remote-User the portal cannot use:
  copies=… parts=… length=… classes=… comma=… space=… at=…`). `Remote-Name` (optional) is only shown:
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
  'none'`, the style and its font the portal's own files (`style-src 'self'`, `font-src
  'self'`), images from the portal, forms to the portal, no frames, no scripts, nothing inline),
  `nosniff`, `no-referrer`, `no-store` (but the public front page, the style, the font and the
  icon, which hold nobody's data); `Cross-Origin-Resource-Policy: same-origin` on every answer but
  the icon's (`/icon`, `/favicon.ico`: `cross-origin`, so another site, such as a start page, may
  show it).
- **Files read** are capped (the request files 2 MB, the statuses 1 MB, an import's and a
  control request 4 KB, the icon 1 MB) and never
  followed through a link.
- **Process**: non-root (25565), read-only root, no capabilities needed, no access log (the
  people's names), no network egress.

## Deployment (HomeLab)

The `minecraft` role runs the portal's containers (five, six from 0.7.0) in its own Compose project, from the image this
repository's CI publishes, in place of File Browser and the two sign-up containers. From 0.5.0
the folders hold a folder per server (layout v2, the role's migration of today's server to
`main`), and every mode reads the host's `servers-status`:

```yaml
x-portal: &portal
  image: git.ciepiela.org/dawid/minecraft-portal:0.5.0  # a release (Releases); :main follows main
  user: "25565:25565"            # minecraft_uid
  read_only: true
  cap_drop: [ALL]
  security_opt: [no-new-privileges:true]
  mem_limit: 128m
  restart: unless-stopped
  environment: &env
    FAMILY_GROUP: family
    MAINTAINER_GROUP: maintainers
    RESERVED: Steve,Alex          # minecraft_whitelist (main's alone)
    READ_ONLY: "0"                # "1" while the migration runs
x-status: &status /data/apps/minecraft/servers-status:/data/servers-status:ro
x-people: &people /opt/minecraft/people:/data/people:ro
services:
  portal:
    <<: *portal
    environment: {<<: *env, MODE: view, APPLIED_DIR: /data/applied}
    volumes:
      - /opt/minecraft/portal.secret:/run/secrets/portal:ro
      - *status
      - *people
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
      - *status
      - *people
      - /data/apps/minecraft/signup:/data/requests:ro
      - /data/apps/minecraft/signup-decisions:/data/decisions
    networks: {minecraft-portal-decide: {aliases: [homelab-minecraft-portal-decide]}}
  portal-packs:
    <<: *portal
    environment: {<<: *env, MODE: packs, MAX_UPLOAD_MB: "256"}
    volumes:
      - /opt/minecraft/portal.secret:/run/secrets/portal:ro
      - *status
      - /data/apps/minecraft/packs:/data/packs
    networks: {minecraft-portal-packs: {aliases: [homelab-minecraft-portal-packs]}}
  portal-imports:
    <<: *portal
    environment: {<<: *env, MODE: imports, MAX_IMPORT_MB: "4096"}
    volumes:
      - /opt/minecraft/portal.secret:/run/secrets/portal:ro
      - *status
      - /data/apps/minecraft/imports:/data/imports
      - /data/apps/minecraft/import-status:/data/import-status:ro
    networks: {minecraft-portal-imports: {aliases: [homelab-minecraft-portal-imports]}}
  portal-control:
    <<: *portal
    environment: {<<: *env, MODE: control, STARTS_PER_HOUR: "3"}
    volumes:
      - /opt/minecraft/portal.secret:/run/secrets/portal:ro
      - *status
      - *people
      - /data/apps/minecraft/signup:/data/requests:ro
      - /data/apps/minecraft/signup-decisions:/data/decisions:ro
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

The proxy's routers as in [Routes](#routes), each through the forward
authentication that passes `Remote-User`, `Remote-Groups`, `Remote-Email` and `Remote-Name`;
every container gets `SIGN_OUT_URL` (Authelia's logout, `rd` the portal's address) and, with
Authelia's users named by mail, `USER_DOMAIN`; the uploads' routers need no body limit below
`MAX_UPLOAD_MB` and `MAX_IMPORT_MB`, and a read timeout of at
least the upload's time (`IMPORT_SECONDS` for a world). `view` also sets `MAX_IMPORT_MB` (the page
says the limit). The role copies the start page's icon (192 pixels) to
`<project>/branding/icon.png`. The secret is one file for all of them (the tokens name their form, so
one form's token is no other's).

**What the role renders and mounts for 0.5.0 (HomeLab step B):**

1. **Layout v2**: every per-function folder (`signup`, `signup-decisions`, `signup-status`,
   `packs`, `applied`, `imports`, `import-status`, `world-backups`) root-owned, 0755, with a
   folder per server inside; today's contents moved to `<folder>/main/`. The `<id>` folders the
   portal writes (`signup/<id>`, `signup-decisions/<id>`, `packs/<id>`, `imports/<id>`) belong to
   25565 (0750); `signup-status/<id>`, `import-status/<id>`, `applied/<id>` to root (0755, the
   files 0644); `world-backups/<id>` root, group 25565, 2750 (each backup 0640). `control/` and
   `control-status/` stay flat. The container paths are those of 0.4: only the host folders gain
   their `main/`.
2. **`<data>/servers-status/status.json`** (root, folder 0755, file 0644), rendered by the
   `minecraft-servers` skeleton at least every minute (fresher than five minutes, or the portal
   is read-only), in the form above: with the registry of `main` alone, `main`'s `instance`,
   `title` (`Minecraft`), `address`, `state: active`, `tier`, `owner` (`minecraft_main_owner`),
   `managers: []`, `stale_grants: []`, `running`.
3. **`<project>/people/people.json`** (root, folder 0755, file 0644) from `homelab_people`: each
   person's `groups` (Authelia's), and their Minecraft names (`minecraft`) where the inventory
   knows them, so the people behind the inventory's names (`minecraft_whitelist`) keep starting
   main (owner decision 4).
4. **The mounts** of the table above: `servers-status` into all five, `people` into `view`,
   `decide` and `control`, and the sign-ups read-only into `control`.
5. **The environment**: no `SERVERS`, `REQUESTS_FILE`, `DECISIONS_FILE`, `STATUS_FILE` or
   `IMPORT_STATUS_FILE` (the last four stop a container); `READ_ONLY=1` on `view` while the
   migration runs, the writers stopped.
6. **The host's jobs** take the requests' `instance` (control, imports; and the sign-ups'
   entries, an added field) and refuse another one than the registry's (`stale_instance`).
7. Pin `0.5.0`; the rollback of the migration pins `0.4.x` again.

**What 0.7.0 adds (HomeLab step D, self-service):**

1. **`<data>/server-requests/`** (25565, 0750, flat) and the sixth container, `servers`:

   ```yaml
     portal-servers:
       <<: *portal
       environment: {<<: *env, MODE: servers}   # RESERVED_SERVERS: the role's minecraft_reserved_names
       volumes:
         - /opt/minecraft/portal.secret:/run/secrets/portal:ro
         - *status
         - *people
         - /data/apps/minecraft/server-requests:/data/server-requests
       networks: {minecraft-portal-servers: {aliases: [homelab-minecraft-portal-servers]}}
   ```

   `people` is mounted into `servers` too; `minecraft-portal-servers: {internal: true}`.
2. **Its router**: the eight `Path`s `/servers/create`, `/servers/delete`, `/servers/undelete`,
   `/servers/grant`, `/servers/revoke`, `/servers/transfer`, `/servers/tier`, `/servers/title`
   to `servers`, through the forward authentication like the other writers.
3. **The public modpack's router** (Public modpack): `PathRegexp(`^/p/[a-z0-9][a-z0-9-]{0,31}\.mrpack$`)`
   to `view` without the sign-in, the `Remote-*` headers stripped, rate-limited.
4. **`minecraft-servers`** reads `server-requests/` as the table in File contracts says (the
   version, every field, the name rules, the reserved names, `by` against `people.json` and the
   registry, the instance, replays) and reports each request under `requests`, with `limits`,
   `deleted` and `running.players` / `running.empty_since` in `servers-status`.
5. **`minecraft-control`** takes a start's `replace` (design section 8) and refuses it with
   `replace_refused` when its own rule disagrees.
6. Pin `0.7.0`. Without step D the new pages still work: `/new` and `/s/<id>/access` write
   requests nobody takes (so ship them together), and no replace is offered while `running` lacks
   the new fields beyond the managers' and maintainers'.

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

The headings' font, `src/minecraft_portal/static/fonts/PixelifySans.woff2`, is **Pixelify Sans**
by Stefie Justprince (Copyright 2021 The Pixelify Sans Project Authors), licensed under the
**SIL Open Font License 1.1** ([its text](src/minecraft_portal/static/fonts/OFL.txt), shipped
beside it). Source: Google Fonts' repository,
`https://github.com/google/fonts/raw/main/ofl/pixelifysans/PixelifySans%5Bwght%5D.ttf` and
`OFL.txt` (commit `0bedc6c6c759146230b4ccf176ae6e2054dd5ea2`; upstream
`https://github.com/eifetx/Pixelify-Sans`), version 1.000, the variable weights 400 to 700 and every
glyph (Latin, Latin Extended, Cyrillic), converted unchanged to WOFF2 with fontTools.
