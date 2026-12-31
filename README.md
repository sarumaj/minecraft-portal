# minecraft-portal

![The public front page: a pixel-art scene with Sign in, then the servers Survival (online, 3 of
20 players) and Creative (sleeping), each with its address and a Download the modpack
button](docs/screenshots/front.png)

The web portal of a group's Minecraft servers (a family, a club, friends), at one address behind a
reverse proxy with forward authentication (for example Traefik with Authelia, or any proxy that
signs people in and passes who they are and their groups as headers, [Security](#security)). The
portal runs no Minecraft server itself: a program on the host does (here simply *the host*), and the
two talk only through files ([File contracts](#file-contracts)). The host reports its servers
(`servers-status`, [File contracts](#file-contracts)); each has its own pages under `/s/<id>/`:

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
  their purge date and their undeletion (none for one the host is bringing back already).
- **`/s/<id>/options` a server's options** (its managers and the maintainers): every setting of
  the server in one form, saved by the button in its last card (the server page shows the basics
  as they are, with a link here): the basics (difficulty and default game mode, which apply at
  once, PvP, the distances, the most players), then the settings of `server.properties` (hardcore,
  forced game mode, command blocks,
  flight, spawn protection, the Nether, monsters, animals, villagers, the message of the day with
  a preview of its formatting codes), as the server's own `server.properties`
  has them, and what was asked for that applies at the next start. Only owners and admins
  switch command blocks on.

  Each group says once when its changes apply; a field says only what differs (set by the
  administrator, a value asked for), its hint below it.

  ![The Survival server's options as its owner: the server icon, The basics with difficulty and
  game mode applying at once, Game, Server list with the message of the day in colour and Save
  the settings inside its card, then the game rules with their own save](docs/screenshots/options.png)

  ![The same options page on a phone](docs/screenshots/options-phone.png)

- **`/s/<id>/access` a server's access page** (its managers and the maintainers): its owner and
  managers; the maintainers grant and revoke its management, hand its ownership to another
  maintainer, change its memory tier and delete it (its name typed; no deletion for a server the
  host manages itself, `"kind": "role"`, and the tier there only while the host says it takes one,
  `tier_change`: a note says which); its managers change its title too.

  ![The access page of main, a server the host manages, with the tier offered (tier_change): the
  answer to a tier request the host refused, saying why, the note "it cannot be deleted from here;
  its memory can be changed below", and the Memory card](docs/screenshots/tier-change.png)

  ![The same page on a phone](docs/screenshots/tier-change-phone.png)
- **`/s/<id>/` the server page**: the server's state (online, starting, sleeping, stopped,
  failed, being changed), who is online, its Minecraft version and modpack, its owner and
  managers, for everyone signed in; the players on its whitelist, its managers and the
  maintainers may start it while it does not run (sleeping, stopped, failed or its state not
  known: the Aternos model); while another server runs (one at a time) that one is named, and
  who may stop it for this one (its managers and the maintainers, anyone once it has been empty
  three minutes, never a local account a host-managed server) gets "Stop it and start this one",
  the others when it will sleep; its managers and the maintainers also stop and restart it, give
  and take operator rights, kick, ban and pardon, and change a few safe settings.
- **`/s/<id>/packs` the modpack page**: the Modrinth modpack (`.mrpack`) the server runs, every
  uploaded pack with its size and date, downloads for the family; for the maintainers the upload
  of a new pack and the deletion of an old one (never the one the server runs).
- **`/s/<id>/join` the sign-up page**: a family member asks for a Minecraft name to be
  whitelisted on the server, their own or a friend's, and sees their requests' states; its
  managers and the maintainers also see the requests waiting and the recent decisions, and
  approve, deny or remove. They also let a name in at once (a request in their name and its
  approval, so the whitelist job needs nothing new), and see the server's own whitelist as the
  host reads it back, names added on the server (the console, by hand) marked. Those who decide
  find the requests waiting right below their own card (whose request form is folded away for
  them), "Let a name in" after the decisions, and a long whitelist or list of mods folded with its
  count.

  ![The join page as a manager: the own request form folded, the mods players need folded with
  27, then the request waiting with Approve and Deny, Let in, the recent denials, and "Let a name
  in" with the whitelist folded with 40](docs/screenshots/join-direct.png)

  ![The same join page on a phone](docs/screenshots/join-phone.png)

  ![The server page's players card as the server's owner: who is online, operators, the bans with
  when, by whom and why, the banned addresses, and "Delete a player's
  data"](docs/screenshots/players.png)

  ![Every list's buttons in a column at the right edge, whatever each row's text: players online,
  operators, bans](docs/screenshots/players-rows.png)

  ![The same on a phone: the buttons below each row's text, at the right
  edge](docs/screenshots/players-rows-phone.png)

- **`/s/<id>/import` the world import page** (maintainers): a world from another Minecraft Java
  server, uploaded as its folder's or its backup's archive (`.zip`, `.tar.gz`), with what to bring
  besides the map (the players' data, the Nether and the End, the mods' data, the settings); the
  imports with the state the host reports, and the cancellation of one that waits. As often as
  wanted: each import replaces the world.
- **`/s/<id>/mods` the mods page** (when the server has one, [Mods](#mods)): the extra mods
  from Modrinth the server loads besides its modpack, whether players need them too; its
  managers and the maintainers search Modrinth (filtered to the server's loader and Minecraft
  version; data packs and, on Paper or Purpur, plugins as the host takes them), see what a
  project's newest version needs before adding it, add, remove and pin a version
  (`/s/<id>/mods/<project>`), and a newer version of a pinned one is marked.
- **`/s/<id>/resourcepack` the resource pack page** (its managers and the maintainers; its own
  tab), [Resource pack](#resource-pack): what the server offers players now, the pack chosen from
  Modrinth with the host's word on it, and the resource pack's address fields of
  `server.properties` (on the options page before).
- **`/s/<id>/backups` the world backups page** (its managers and the maintainers): every world
  backup with its time, why it was made and its size, its download, its restore, and a backup
  now. The last backup before a deletion (`-final`): the maintainers alone.
- **`/profile` the person's profile** (everyone signed in, from the name in the top bar): who the
  sign-in says they are, and their Minecraft names, which they keep themselves when the
  deployment sets `PROFILES_DIR` ([People and roles](#people-and-roles)).

The servers as a maintainer sees them (each with its state, address, what it runs, players and
owner, a new server, and "Stop Survival and start this one" while another runs):

![The servers page as a maintainer: New server, then Survival online on Minecraft 1.21.11 with
Fabric and 3 of 20 players, and Creative sleeping on Minecraft 26.1 · Vanilla (Fabric), each owned by the
maintainer, Creative with Stop Survival and start this one](docs/screenshots/servers.png)

A server's page, here as one of its managers (its state scene, who is online as blocky faces,
its version, modpack, owner and managers, then the managers' controls), on a computer and on a
phone:

![The Survival server's page as its manager: the server switcher, the state Online with 3 of 20
players and their faces, the Minecraft version, modpack, sleep time, owner and managers, then
Restart and Stop](docs/screenshots/server.png)

A busy server's page stays short: ten faces and how many more, the players card's lists (online,
operators, bans, banned addresses) folded with their counts when longer than ten, the form for
someone not online folded, the five newest requests with the earlier ones folded, and no usage
card while the server does not run:

![A busy server's page as its owner: ten faces and "and 5 more", the usage, the controls, the
players card with Online now 15 and Banned 12 folded, Operators 3 and Banned addresses 5 open,
the settings, and five recent actions with "15 earlier"](docs/screenshots/server-busy.png)

![The same page on a phone](docs/screenshots/server-busy-phone.png)

Every list that can get long (Modrinth's search results, the mods, a mod's or modpack's versions,
the files of a folder, the backups, the players online, operators, bans and banned addresses, the
whitelist and the mods players need, the requests waiting, managers and roles, accounts, recent
actions, uploaded modpacks, imports, deleted servers and the servers list) shows 25 rows at a
time with one pager under it: Previous, the page numbers (the current one marked for screen
readers too) and Next, which stay in place, disabled at either end. The page is in the address
(`?backups-page=2`), so without script the pager's links ask for it, and a reload shows it. With
the script the pages turn without loading again, and a list of more than ten gets a filter box
above it: typing shows the rows that contain the text, from the first page, with how many match.
The page and the filter come back after a reload or a form sent from the list (removing one of its
mods shows the page it was on). Modrinth's search is paged by Modrinth (its offset), with the same
pager. The backups are grouped by day and the mods by kind (mods, data packs, plugins) when a
server has more than one:

![The backups page: a filter box, backups grouped by day, the pager under the
list](docs/screenshots/backups-pages.png)

![The same list on a phone](docs/screenshots/backups-pages-phone.png)

![Kick opened in a player's row: "Player_03 is disconnected at once (whatever they are doing) and
may join again" with the red "Kick Player_03"](docs/screenshots/confirm-kick.png)

![The same on a phone](docs/screenshots/confirm-kick-phone.png)

On a phone the server's pages sit behind one "Menu" button (naming the page shown), the top bar
scrolls away with the page, and the server switcher keeps to the screen's width:

![A server page at phone width: the top bar with Menu: Server and what is under way, the server
strip with a long title and address wrapped and the switcher at full width, then the state
scene](docs/screenshots/server-phone.png)

![The menu opened on a phone: the server's pages in three columns, Mods marked](docs/screenshots/menu-phone.png)

![The top of a server page on a computer: the pages' links in the bar, the server strip with a
long title and address and the switcher at the right](docs/screenshots/server-strip.png)

An empty server says when it goes to sleep, and anyone who may start it can keep it awake longer;
the page names who started it, a player joining in Minecraft too:

![A family member's view of an empty Survival server: started by Steve joining in Minecraft, it
goes to sleep at 10:22 UTC in 22 minutes unless someone joins, and a button keeps it awake 15
more minutes](docs/screenshots/server-sleep.png)

Every time a page shows is in the reader's own time zone: the portal writes it in UTC
("2026-12-14 10:22 UTC") inside a `<time>` with its UTC `datetime`, and the page's script shows it
in the browser's zone ("2026-12-14 11:22" in Berlin in winter), the UTC text kept as its tooltip;
without the script the UTC text stays. The texts that come by `/progress` (an operation's detail)
and the backups' day headings stay in UTC.

![The same server page read in Berlin: started 2026-12-14 10:10, it goes to sleep at 11:22 (in 22
min), as of 2026-12-14 10:59](docs/screenshots/local-times.png)

![The same on a phone](docs/screenshots/local-times-phone.png)

Two kinds of groups of the proxy matter, both configurable ([People and roles](#people-and-roles)):
the players (`PLAYER_GROUPS`, else `FAMILY_GROUP`, default `family`), who use the portal and ask
to be let in, and the maintainers (`ADMIN_GROUPS`, else `MAINTAINER_GROUP`, default
`maintainers`), who run every server. Below, "the family" means the players, whatever their
groups are called.

The roles ([Roles and permissions](#roles-and-permissions) has every permission):

| Role    | Scope                | Who holds it                                                                                                                | May                                                                                                                                   |
|---------|----------------------|-----------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------|
| admin   | global only          | one of `ADMIN_GROUPS` (and, while it is there, in `people.json`'s); never granted                                           | everything on every server (the host-managed ones too), new servers, undeletions, global roles                                        |
| owner   | one server           | a grant (an admin's); the host's `owner` is shown as one while an admin                                                     | everything on that server but the ownership's transfer and the last backup before a deletion; grants manager, player and viewer there |
| manager | one server           | a grant (an admin's or its owner's); the host's `managers` while players (headers and `people.json`), not in `stale_grants` | start, stop, restart, settings, players, operators, extra mods, sign-up decisions, backups (no restore), the title                    |
| player  | one server or global | `PLAYER_GROUPS`, or a grant                                                                                                 | the server's page, packs and mods' list, sign-ups; a start while on its whitelist                                                     |
| viewer  | one server or global | a grant                                                                                                                     | the server's status page alone                                                                                                        |

A family member is on a server's whitelist when a sign-up of their own (`kind: self`) is approved
there (one of the server's instance, or one without an instance: main's of 0.4), or a Minecraft name
`people.json` gives them is approved there or (main alone) is one of the names the host always lets
in (`RESERVED`), or, without names in `people.json`, a name on their profile is approved there in a
sign-up they made themselves.

This repository holds the portal alone. The host's side (its jobs, below) is not part of it: a
deployment brings its own, written to the [File contracts](#file-contracts) and the
[host setup](#host-setup). The servers themselves are never touched: the host's own jobs read
what the portal writes (the pack job puts a server on its newest pack, the whitelist job lets
the approved names in and sends the mails, the import job checks an uploaded world and puts it
in place, the control job starts, stops and backs up a server, puts it to sleep when nobody
plays, and reports its state, the servers job reports the servers).

Flask with Jinja templates under gunicorn (Python 3.14), no external asset, and one small script of
its own as an enhancement (a long operation's progress refreshing itself, an upload's percent:
[Progress](#progress); every page works without it); English only (`<html lang="en">`); light and
dark (`prefers-color-scheme`), phone first, WCAG AA contrast in both, no motion under
`prefers-reduced-motion`. The look is Minecraft's own interface: square pixel borders, bevelled
buttons, grass and dirt bands, 8×8 pixel icons (inline SVG), a status scene per server state,
players as blocky faces; every action that stops, disconnects, locks out, takes a right back,
deletes or switches (stop, restart, kick, ban, remove, delete, restore, an import's cancel, taking
back a manager or a role, disabling an account, taking a shared log down, fetching a modpack,
switching the software) opens the same red confirmation first (`details`, no script): what happens,
and a red button naming whom or what it hits; a rename is the same disclosure, plain. Where a player
or manager is told to tell a maintainer, a maintainer reads that the portal's and the host's logs
say why. Every page has the same frame: a skip link, the top bar (the icon and the site's name, the
pages, who is signed in and the sign-out link when `SIGN_OUT_URL` is set; Sign in on the front page)
and the footer (`minecraft-portal <version>`, who is signed in).

## Modes

One image, run as six containers (a seventh, `live`, for the [live updates](#live-updates)), each
with only the mounts it needs, so the one the family reaches with every page view can never approve
a name, change a pack, import a world, act on a server or make or delete one:

| `MODE`    | Answers                                                                       | Writes                               | Role checked                                         |
|-----------|-------------------------------------------------------------------------------|--------------------------------------|------------------------------------------------------|
| `view`    | the pages, the downloads, the family's requests                               | `<id>/requests.json`, profiles       | family (more for managers and maintainers)           |
| `decide`  | the sign-up decisions                                                         | `<id>/decisions.json` only           | the server's managers, maintainers                   |
| `packs`   | the maintainers' uploads and deletions, the icon                              | the packs' `<id>` folders only       | maintainers (the icon: managers)                     |
| `imports` | the maintainers' world uploads and cancels                                    | the imports' `<id>` folders only     | maintainers                                          |
| `control` | the starts, the server controls, the extra mods                               | the control folder, `<id>/mods.json` | whitelisted players' starts, managers, maintainers   |
| `servers` | the servers' lifecycle (create, delete, …)                                    | the server-requests folder only      | maintainers (a title: managers; a duplicate: owners) |
| `live`    | the live updates (`/live`, Server-Sent Events; [Live updates](#live-updates)) | nothing                              | family (each topic its permission)                   |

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

| Method | Path                                                                                                       | Mode      | What                                                                                                                                  |
|--------|------------------------------------------------------------------------------------------------------------|-----------|---------------------------------------------------------------------------------------------------------------------------------------|
| GET    | `/`                                                                                                        | `view`    | the public front page, for anybody: never reads the proxy's headers (Public front page)                                               |
| GET    | `/servers`                                                                                                 | `view`    | the servers (family, maintainers)                                                                                                     |
| GET    | `/signin`                                                                                                  | `view`    | 303 to `/servers` (family, maintainers; behind the proxy's sign-in, which sends a visitor to sign in)                                 |
| GET    | `/s?id=<id>`                                                                                               | `view`    | 303 to `/s/<id>/` (the header's server switcher, a GET form)                                                                          |
| GET    | `/s/<id>/`                                                                                                 | `view`    | the server page (family, maintainers)                                                                                                 |
| GET    | `/s/<id>/packs`                                                                                            | `view`    | the modpack page (family, maintainers)                                                                                                |
| GET    | `/s/<id>/packs/<name>`                                                                                     | `view`    | a pack's download, as an attachment (family, maintainers)                                                                             |
| GET    | `/s/<id>/join`                                                                                             | `view`    | the sign-up page (family, maintainers)                                                                                                |
| POST   | `/join`                                                                                                    | `view`    | a request (family), then 303 to `/s/<id>/join`; `direct=1` (managers): 307 to `/join/decide`                                          |
| GET    | `/s/<id>/import`                                                                                           | `view`    | the world import page (maintainers)                                                                                                   |
| GET    | `/s/<id>/backups`                                                                                          | `view`    | the world backups page (managers, maintainers)                                                                                        |
| GET    | `/s/<id>/backups/<name>`                                                                                   | `view`    | a world backup's download, as an attachment (managers, maintainers)                                                                   |
| GET    | `/p/<id>.mrpack`                                                                                           | `view`    | the server's current modpack, for anybody (no person; Public modpack)                                                                 |
| GET    | `/s/<id>/options`                                                                                          | `view`    | the options page (managers, maintainers)                                                                                              |
| GET    | `/s/<id>/access`                                                                                           | `view`    | the access page (managers, maintainers)                                                                                               |
| GET    | `/s/<id>/resourcepack`                                                                                     | `view`    | the resource pack page ([Resource pack](#resource-pack); managers, maintainers; the search: with `resource_packs`)                    |
| GET    | `/s/<id>/resourcepack/<project>`                                                                           | `view`    | a resource pack's versions for the server's Minecraft version, each to choose (managers, maintainers)                                 |
| GET    | `/new`                                                                                                     | `view`    | the form for a new server (maintainers)                                                                                               |
| GET    | `/deleted`                                                                                                 | `view`    | the deleted servers in their grace period (maintainers)                                                                               |
| GET    | `/roles`                                                                                                   | `view`    | the roles given in the portal; the global ones' form (admins)                                                                         |
| POST   | `/roles/grant`, `/roles/revoke`                                                                            | `view`    | a role given or taken back (admins; a server's owners there), then 303 back                                                           |
| GET    | `/signin/oidc`                                                                                             | `view`    | the issuer's sign-in (`LOCAL_ACCOUNTS=1`: `/signin` offers it and a passkey's)                                                        |
| POST   | `/signin/passkey`                                                                                          | `view`    | a local account's passkey sign-in, then 303 to `/servers`                                                                             |
| GET    | `/invite?t=<token>`                                                                                        | `view`    | an invite's page: the passkey's registration (no sign-in)                                                                             |
| POST   | `/invite`                                                                                                  | `view`    | the passkey registered, the friend signed in, then 303 to `/profile`                                                                  |
| GET    | `/accounts`                                                                                                | `view`    | the local accounts (admins)                                                                                                           |
| POST   | `/accounts`                                                                                                | `view`    | a local account made, invited, renamed, disabled, removed (admins)                                                                    |
| GET    | `/static/passkey.js`                                                                                       | `view`    | the passkey pages' script (no sign-in)                                                                                                |
| GET    | `/auth/discord/start`                                                                                      | `view`    | to Discord's consent page for a sign-in                                                                                               |
| POST   | `/auth/discord/start`                                                                                      | `view`    | the invite page's form (`t`): to Discord's consent page for the invite's link                                                         |
| GET    | `/auth/discord/callback`                                                                                   | `view`    | Discord's answer: a linked friend signed in, or the link made                                                                         |
| POST   | `/auth/discord/link`, `/profile/provider`                                                                  | `view`    | a signed-in friend links (with their password) or unlinks Discord                                                                     |
| GET    | `/profile`                                                                                                 | `view`    | the person's profile: who they are, their Minecraft names (family, maintainers)                                                       |
| POST   | `/profile`                                                                                                 | `view`    | their own Minecraft names (`PROFILES_DIR`), then 303 to `/profile`                                                                    |
| GET    | `/icon`, `/favicon.ico`                                                                                    | `view`    | the icon (the deployment's, else a neutral one)                                                                                       |
| GET    | `/static/portal.css`                                                                                       | `view`    | the pages' style (every page, also the writers' answers)                                                                              |
| GET    | `/static/fonts/PixelifySans.woff2`                                                                         | `view`    | the headings' font (`font/woff2`, cached for a year)                                                                                  |
| GET    | `/static/portal.js`                                                                                        | `view`    | the pages' script ([Progress](#progress); family, maintainers)                                                                        |
| GET    | `/s/<id>/mods`                                                                                             | `view`    | the mods page ([Mods](#mods); family, maintainers; the search: managers, maintainers)                                                 |
| GET    | `/s/<id>/mods/<project>` (`kind`)                                                                          | `view`    | a mod's versions that fit the server and what the newest needs (managers, maintainers)                                                |
| GET    | `/s/<id>/modpacks`, `/s/<id>/modpacks/<project>`                                                           | `view`    | Modrinth's Fabric modpacks, a modpack's versions to fetch (maintainers; the host's `modpack_fetch`)                                   |
| GET    | `/s/<id>/usage`                                                                                            | `view`    | the usage card's content alone, refreshed by the script (`SERVER_STATS_DIR`; `server.stats`)                                          |
| GET    | `/s/<id>/log`                                                                                              | `view`    | the server's log: the host's redacted tail, refreshed by the script (`SERVER_LOGS_DIR`; `server.log`)                                 |
| GET    | `/s/<id>/files`, `/s/<id>/files/<path>`                                                                    | `view`    | the host's copy of the allowlisted files, one text file and its edit form (`SERVER_FILES_DIR`; `server.files`)                        |
| GET    | `/s/<id>/log/part`                                                                                         | `view`    | the log's lines alone, for the script (`?only=problems`: errors and warnings)                                                         |
| GET    | `/s/<id>/log.txt`                                                                                          | `view`    | the log's lines as a text file                                                                                                        |
| POST   | `/s/<id>/log/share` (`confirm`; `action`: `remove`)                                                        | `view`    | the log shared at mclo.gs, or that share taken down ([Logs](#logs); `MCLOGS_API`; `server.log.share`), then 303 back                  |
| GET    | `/s/<id>/icon.png`                                                                                         | `view`    | the server's icon (`packs/<id>/ICON.png`, while the host copies icons; family, maintainers)                                           |
| POST   | `/profile/notify` (`crash_mails`)                                                                          | `view`    | the person's crash mails (`PROFILES_DIR`, while the host mails crashes), then 303 to `/profile`                                       |
| GET    | `/s/<id>/console`                                                                                          | `view`    | the console's commands sent lately with the host's answers, for the script (`server.console`)                                         |
| GET    | `/progress`                                                                                                | `view`    | the operations under way as JSON, for the script ([Progress](#progress); family, maintainers)                                         |
| GET    | `/live?s=<id>&on=<topics>`                                                                                 | `live`    | the page's live stream, Server-Sent Events ([Live updates](#live-updates); family, maintainers)                                       |
| GET    | `/server[?server=<id>]`, `/join`, `/join/admin`, `/import`, `/backups`, `/backups/<name>`, `/packs/<name>` | `view`    | 301 to main's page (`/s/main/…`; `/server?server=<id>` that server's): the addresses of 0.4, kept for good                            |
| GET    | `/files[/…]`, `/download[/…]`                                                                              | `view`    | 301 to `/s/main/packs` (an earlier file browser's and download page's addresses)                                                      |
| POST   | `/join/decide`                                                                                             | `decide`  | a decision (managers, maintainers), then 303 to `/s/<id>/join`                                                                        |
| POST   | `/packs/upload?server=<id>&instance=<hex>`                                                                 | `packs`   | an upload (maintainers), then 303 to `/s/<id>/packs`; with `&step=…` a resumable upload's step (JSON; Resumable uploads)              |
| POST   | `/packs/delete`                                                                                            | `packs`   | a deletion (maintainers), then 303 to `/s/<id>/packs`                                                                                 |
| POST   | `/packs/software` (`action`: `choose` with `choice`, `confirm`; `clear`)                                   | `packs`   | a software and version chosen or taken back (maintainers), then 303 to `/s/<id>/packs`                                                |
| POST   | `/packs/modrinth` (a signed offer)                                                                         | `packs`   | a modpack from Modrinth left for the host to fetch (`FETCH.json`; maintainers), then 303 to `/s/<id>/packs`                           |
| POST   | `/packs/icon?server=<id>&instance=<hex>` (a PNG; a plain form: `action` `remove`)                          | `packs`   | the server's icon checked and drawn again, or removed (`server.settings`, while the host copies icons), then 303 to `/s/<id>/options` |
| POST   | `/import/upload?server=<id>&instance=<hex>`                                                                | `imports` | a world's archive (maintainers), then 303 to `/s/<id>/import`; with `&step=…` a resumable upload's step (JSON)                        |
| POST   | `/import/cancel`                                                                                           | `imports` | a waiting import cancelled (maintainers), then 303 back                                                                               |
| POST   | `/server/start` (`replace_server`, `replace_instance`)                                                     | `control` | a start that stops the server that runs first (its managers, maintainers; anyone once it has been empty `REPLACE_EMPTY_MINUTES`)      |
| POST   | `/server/start`                                                                                            | `control` | a start (whitelisted players, managers, maintainers), then 303 to `/s/<id>/`                                                          |
| POST   | `/server/start` (`awake=1`)                                                                                | `control` | a keep-awake of the online server (who may start it, `KEEP_AWAKE_PER_HOUR` an hour each), then 303                                    |
| POST   | `/server/stop`, `/server/restart`                                                                          | `control` | a stop, a restart (moderators, maintainers), then 303 to `/s/<id>/`                                                                   |
| POST   | `/server/players`                                                                                          | `control` | op, deop, kick, ban, pardon (managers, maintainers); IP bans, one player's data (owners, admins); then 303 back                       |
| POST   | `/server/settings`                                                                                         | `control` | the settings (managers, maintainers), then 303 to `/s/<id>/` (`?page=options`, `?page=resourcepack`: that page)                       |
| POST   | `/server/mods` (`action`: `add`, `remove`, `pin`)                                                          | `control` | a change of the extra mods (managers, maintainers), then 303 to `/s/<id>/mods`                                                        |
| POST   | `/server/mods?page=resourcepack` (`action`: `pack_choose`, `pack_options`, `pack_remove`)                  | `control` | a change of the resource pack ([Resource pack](#resource-pack); managers, maintainers), then 303 to `/s/<id>/resourcepack`            |
| POST   | `/server/console` (`command`)                                                                              | `control` | a console command ([Console](#console)), then 303 to `/s/<id>/log`                                                                    |
| POST   | `/server/files` (`file`, `base`, `content`)                                                                | `control` | an edit of one text file left for the host ([Files](#files)), then 303 to `/s/<id>/files`                                             |
| POST   | `/backups/create`, `/backups/restore`                                                                      | `control` | a backup now, a restore (managers, maintainers), then 303 back                                                                        |
| POST   | `/backups/create` (`download=1`)                                                                           | `control` | a backup whose download the backups page offers once done, then 303 back                                                              |
| POST   | `/server/world` (`action`, `confirm`, …)                                                                   | `control` | a new world or a Nether/End reset (owners, admins), then 303 to `/s/<id>/`                                                            |
| POST   | `/servers/create`, `/servers/undelete`                                                                     | `servers` | a new server, an undeletion (maintainers), then 303 to `/servers`, `/deleted`                                                         |
| POST   | `/servers/delete`                                                                                          | `servers` | a deletion, its name typed (maintainers), then 303 to `/servers`                                                                      |
| POST   | `/servers/grant`, `/servers/revoke`, `/servers/transfer`, `/servers/tier`                                  | `servers` | a server's managers, owner, tier (maintainers), then 303 to `/s/<id>/access`                                                          |
| POST   | `/servers/title`                                                                                           | `servers` | a server's title (managers, maintainers), then 303 to `/s/<id>/access`                                                                |
| POST   | `/servers/duplicate` (`name`, `title`)                                                                     | `servers` | a new server as a copy of this one, world and all (`server.duplicate`: owners, admins; while the host duplicates), then 303 back      |
| GET    | the writers' paths above                                                                                   | any       | 303 to main's page                                                                                                                    |
| GET    | `/healthz`                                                                                                 | any       | `ok` (the image's health check)                                                                                                       |

Every other path is 404 in every mode (also `/s/<id>/…` of a server the host does not list), and
each mode answers 404 for the others' routes. A form's answer names a fixed message (`?m=<key>`);
nothing a person typed is ever reflected. A lifecycle request's answer also names the request's
id (`&r=<id>`, the one the portal wrote): the page it leads to (`/servers`, `/deleted`, the
access page) shows the host's answer from `servers-status`'s `requests`, waiting, under way, done,
or not done with the reason's fixed text (`not_allowed`, …); its message says only that it was
requested, never that it is done.

The proxy's routes, all behind the same forward authentication (which must pass
`Remote-User`, `Remote-Groups` and `Remote-Email`, optionally `Remote-Name`, or the headers named
by `HEADER_USER`, `HEADER_GROUPS`, `HEADER_EMAIL` and `HEADER_NAME`, and strip the client's
copies), are those of 0.4 (the uploads' query does not change a `Path` rule) and, from
0.7.0, the servers mode's paths:

| Rule                                                                                        | Container |
|---------------------------------------------------------------------------------------------|-----------|
| `` Host(…) && Path(`/join/decide`) ``                                                       | `decide`  |
| `` Host(…) && (Path(`/packs/upload`) \|\| … \|\| Path(`/packs/icon`)) `` (the 5 paths)      | `packs`   |
| `` Host(…) && (Path(`/import/upload`) \|\| Path(`/import/cancel`)) ``                       | `imports` |
| `` Host(…) && (Path(`/server/start`) \|\| … \|\| Path(`/server/files`)) `` (the 11 paths)   | `control` |
| `` Host(…) && (Path(`/servers/create`) \|\| … \|\| Path(`/servers/duplicate`)) `` (9 paths) | `servers` |
| `` Host(…) && PathPrefix(`/live`) `` (no compression, no buffering)                         | `live`    |
| `` Host(…) ``                                                                               | `view`    |

### Public front page

![The public front page at phone width: the scene and Sign in, then each server's card stacked
with its state, address, players and modpack download](docs/screenshots/front-phone.png)

`/` opens without sign-in. It shows the active servers'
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

**The proxy's route for it (the deployment's contract)**: these exact paths, and nothing broader,
may reach `view` without the forward authentication:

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
  `Remote-Email`, `Remote-Name`, or the headers configured in their place) before `view`: the portal
  does not read them on these paths, but the contract keeps a forged identity from ever reaching it
  without the sign-in.
- GET and HEAD only (the portal answers 405 to anything else anyway), and a per-client rate limit at
  the proxy (the portal's own limit is a fallback). The portal's limit keys on `X-Real-Ip`, which
  the proxy must set to the address it was reached from (Traefik does so, replacing a visitor's
  copy: the entry point must not trust forwarded headers from the internet), and `view` stays
  reachable by the proxy alone (its internal network); a value that is no IP address counts as the
  peer.
- **What becomes public**: each active server's `title` and `address` from `servers-status`,
  its state and its player count. Titles and addresses must therefore name no person (no
  "Sam's world"); the owner and managers stay on the signed-in pages.

With Traefik (its dynamic configuration; `portal.example.org` the portal's address and
`minecraft-portal` the service of the `view` container), next to the writers' routers above:

```yaml
http:
  middlewares:
    minecraft-public-headers:
      headers:
        customRequestHeaders:       # an empty value removes the visitor's header
          Remote-User: ""
          Remote-Groups: ""
          Remote-Email: ""
          Remote-Name: ""
    minecraft-public-limit:
      rateLimit: {average: 2, period: 1s, burst: 30}   # per client address
  routers:
    minecraft-public:
      entryPoints: [https]
      rule: >-
        Host(`portal.example.org`) && (Method(`GET`) || Method(`HEAD`)) && (Path(`/`)
        || Path(`/static/portal.css`) || Path(`/static/fonts/PixelifySans.woff2`)
        || Path(`/icon`) || Path(`/favicon.ico`))
      middlewares: [minecraft-public-headers, minecraft-public-limit]
      service: minecraft-portal
      tls: {certresolver: letsencrypt}
```

Its rule is longer than the `view` router's `Host(…)` and so wins by Traefik's default priority
(set `priority` explicitly if the routers get priorities). Without this router everything keeps
working behind the sign-in: `/` then shows the front page to the signed-in too.

### Public modpack

A server's current modpack downloads without sign-in, so who
wants to join can install it first. **`GET`/`HEAD /p/<id>.mrpack`**, the path matching exactly

```text
^/p/[a-z0-9][a-z0-9-]{0,31}\.mrpack$
```

serves the pack an **active** server runs (`CURRENT.txt`'s `The server runs <name>`), the upload of
exactly that name its packs folder lists (a regular file, never through a link), while
`servers-status` is fresh (missing or older than five minutes: 404, and no button), as an attachment
under its own name (`Content-Disposition`, `application/x-modrinth-modpack+zip`,
`Cache-Control: public, max-age=300`). Anything else is 404: an unknown server, one not `active`, no
pack or one not known yet, a current pack no longer listed, any other path. Never another upload, a
backup or a world. Like the front page it never reads `Remote-*` (forged headers change nothing, an
unusable `Remote-User` is no refusal there), names nobody, and answers at most 20 downloads a minute
per client (`X-Real-Ip`; then 429). The front page has a "Download the modpack" button on each
server with a current pack.

**The proxy's route for it (the deployment's contract)**: one more router to `view` without the
forward authentication, with the same header-stripping and rate-limit middlewares as the front
page's:

```yaml
    minecraft-public-pack:
      entryPoints: [https]
      rule: >-
        Host(`portal.example.org`) && (Method(`GET`) || Method(`HEAD`))
        && PathRegexp(`^/p/[a-z0-9][a-z0-9-]{0,31}\.mrpack$`)
      middlewares: [minecraft-public-headers, minecraft-public-limit]
      service: minecraft-portal
      tls: {certresolver: letsencrypt}
```

Without it the download works behind the sign-in (the portal answers it the same either way).

## Progress

Long operations show how far they are when the host reports it (a `progress` object in its status
files, [File contracts](#file-contracts)): a world import (checking, unpacking, backing up, putting
it in place, starting), a start or wake-up (the modpack, the container, Minecraft loading, the
spawn area), a modpack switch, a creation and a deletion. The pages show the stage's fixed text, a
bar (its percent, or a moving bar while the host gives none), how long it has taken and, when the
host says, the step of all steps ("Step 3 of 6"), the units done ("12 of 40 mods") and the time
left ("About 2 min left"): the server page, the backups page and the servers' cards a server's,
the import page each import's, the servers page each lifecycle request's. A host that reports no
progress (one written before it) leaves the pages as they were: the states alone, and a bar
without stage while something waits or runs.

![A server's status while it starts: Starting, the stage Minecraft is loading with its bar at
62 percent for 1 minute, then the players, version and modpack](docs/screenshots/server-starting.png)

**What runs where.** Everything that takes long runs on the host, never in the page: a world
import, a start or restart, a modpack switch, a backup, a restore, a creation or deletion. The forms
only ask for it (a request file, [File contracts](#file-contracts)) and the host's job does it, so
leaving the page, reloading it, hiding or closing the tab never stops it; its state and progress
are read from the host's status files on every page. Only an upload is the browser's: it runs as
long as its page is open (below).

**Under way, on every page.** The top bar of every page of the signed-in lists what is under way
for the person (a server starting or being changed, a control request such as a backup or a
restore not finished; for the maintainers also the imports and lifecycle requests), each with its
stage and percent and a link to the page that shows it; a `<details>` element, so it opens without
the script too; what failed is listed there too (How it ended, [File contracts](#file-contracts))
until dismissed. After another page, a reload or a new tab the list is there at once (it is made
with the page), and the script keeps it up to date (without the script it is as of the page's
load: only a page that shows an operation's bar refreshes itself).

![The join page with the top bar's "1 under way" open: the server Minecraft at Step 6 of 8,
Downloading the modpack's files, 30 percent, and the note that it goes on without the
page](docs/screenshots/running.png)

While a page shows something under way (or a form just asked for something), it refreshes
itself: the portal's script (`/static/portal.js`, the only one, never inline) asks `GET /progress`
every four seconds, updates the bars and the top bar's list, and reloads the page when an
operation it shows ends, one it would show begins or the state of what it shows changes (so a start
that ends before the first poll still shows its outcome), never while an upload runs. After half
an hour (two minutes when only a form's answer started it) it asks less and less often, at last
once a minute, and never stops by itself; a failed ask (no connection) slows it the same way. A
page that shows nothing under way still notes the states it shows and compares them once a
minute, so a change made elsewhere (a start by someone else, a player joining, the host's job
taking a request, a backup's file) shows without a reload by hand. A reload never takes away the
person's work: while they are in a field, have changed one or have a confirmation open, the page
says "This page has news" with a button to show it instead. When the sign-in has ended
(`/progress` answers 403) the page says so and stops asking. A hidden tab asks nothing; when it is
shown again (or a page comes back from the browser's back-forward cache) the script asks at once
and counts its half hour anew. Without the script a page showing an operation reloads every 15
seconds (`<noscript>` refresh).

A form sent says "Sending…" on its button and is not sent a second time (a double click). The
control mode also refuses a second stop, restart, backup or restore of a server while one is not
finished, and a world action (a new world, a dimension reset) while either is (`action_waiting`),
and answers with the request's id (`&c=<id>`): until the host's status lists that request, the
server page (or the backups page) shows it as sent, waiting for the host's job (after the job under
way, if one runs; with since when after five minutes, for an hour at most). The access and deleted
servers' pages refresh themselves until the host has answered the request they just made (`?r=`).

`/progress` answers the signed-in alone (403 otherwise) with `{"ops": {"<key>": {"stage",
"percent", "elapsed", "detail", "label", "href", "stale", "failed"}}, "states": {"<key>":
"<state>"}}`: the texts made by the portal (`label` the server's title, `href` the page that shows
it, `stale` no news within the step's time, `failed` an outcome, not under way), keys `server-<id>`
(its state the registry's and the game's, `active/online`), `failures-<id>`, `requests-<id>` (a
digest of the host's list of its control requests), `players-<id>` (how many play: a number),
`backups-<id>` (how many backups; who may see them), `import-<id>` (whoever may see the server's
import page), `request-<id>` (the maintainers'), `lifecycle-<id>` (a lifecycle request's state:
the maintainers, and whoever may see its server's access page), `failed-<id>-…` (what ended
badly), nobody's name, `no-store`.

### Live updates

With a `live` container and `LIVE=1` on `view`, a page shows changes **as the host writes them**
instead of at its next poll. Each page of the signed-in opens one stream (`EventSource`,
`main[data-stream]`) to **`GET /live?s=<id>&on=<topics>`**, answered by the `live` mode alone as
`text/event-stream` (`Cache-Control: no-store`, `X-Accel-Buffering: no`):

| Event      | When                                                                                                       | The page                                                                       |
|------------|------------------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------|
| `hello`    | at once (`retry: 3000`; `data`: the topics it follows)                                                     | –                                                                              |
| `progress` | `control-status`, `servers-status`, the server's import, sign-up, packs, applied or backups folder changed | asks `/progress` at once (bars, the header's list, a reload on a state change) |
| `usage`    | `server-stats/<id>/` changed (`server.stats`)                                                              | asks its usage card again                                                      |
| `console`  | `control-status` changed (`server.console`)                                                                | asks its console list again                                                    |
| `log`      | the server's append-only log grew (`server.log`; [Logs](#logs))                                            | appends the new lines (`id`: where they end)                                   |
| `end`      | after `LIVE_SECONDS`, or a right lost                                                                      | the browser opens it again (`Last-Event-ID`)                                   |

- **Nothing new is shown through it:** `progress`, `usage` and `console` carry no data; the page
  asks the portal's own, permission-checked addresses. `log` carries the lines the log page shows
  (the host's append-only tail, cleaned and redacted again), at most 500 a time, with `reset` when
  the reader must begin anew (the file is another, or more came at once than 256 KB or 500 lines):
  the page then asks the log's part again, which names where its lines end
  (`X-Portal-Log-From`), and reopens the stream from there.
- **Who:** the person as on every page (the proxy's headers or the portal's session); a topic they
  may not follow is left out (none left: 404); the server they may not see: 404. Their rights are
  checked again every 30 s from the files as they are then (`people.json`, the grants, the
  server; one lost ends the stream); a stream lasts `LIVE_SECONDS`, so the browser comes back
  through the sign-in (and a session's end) regularly.
- **Limits:** `LIVE_PER_PERSON` streams a person (429), `LIVE_CONNECTIONS` in all (503), both with
  `Retry-After: 60`; a comment line every 15 s keeps the connection alive through the proxy.
- **Resume:** a `log` event's `id` is `<inode hex>.<offset>` in the append-only tail; the browser
  sends it back as `Last-Event-ID` when it reconnects (or `?last=` when the page opens it again,
  starting from `data-log-from`, where the lines the page shows end), and gets the lines after it,
  from the rotated file first when the host rotated meanwhile.
- **How changes are seen:** one thread watches the folders with **inotify** (a folder it cannot
  watch, not there yet or without inotify, is looked at every second) and wakes the streams that
  follow it; a burst of writes is one event (100 ms). Events are per folder: a change of the shared
  `control-status` tells every page that follows it, and the page asks `/progress` at most every
  2 s, each part one ask at a time. From a file the host writes to the browser: well under a
  second.
- **Worker model:** the `live` mode is gunicorn's threaded worker with a thread for each stream it
  holds (`LIVE_CONNECTIONS`, plus 4 for the health check and the refusals), in a container of its
  own: the streams never take `view`'s threads, and `view` stays as it is.
- **Fallback:** the pages poll as before beside the stream (their parts once a minute while it is
  open, the log not at all); without `LIVE`, with the stream refused (tried again after a minute;
  a lost connection: the browser's own retry after 3 s), or where the proxy buffers it, they poll
  alone, at their own pace again as soon as the stream is lost. A hidden tab closes its stream. A
  log to begin anew while the reader is scrolled up in it is put in place once they are back at
  its end (asked at its own pace meanwhile; the stream's lines wait for it).
- **The proxy:** route `PathPrefix(`/live`)` to `live` with the same forward authentication, no
  compression and no buffering middleware on it (Traefik passes `text/event-stream` on at once by
  itself), and a write timeout of 0 (Traefik's default) or above `LIVE_SECONDS`.

### Resumable uploads

An upload is the one long action that runs in the browser, so the script makes it resumable:
it sends the pack or world file in chunks of 8 MiB to the same writer address with a `step` in its
query (no other proxy rule needed), each chunk with its SHA-256, and the writer keeps it on its
disk. Leaving the page, reloading it, a lost connection or a tab the browser discarded loses what
the writer has not acknowledged yet (at most the chunk under way):

- **While it runs** the page's other links and forms open in a new tab (a note says so), so
  moving around the panel does not stop it; the top bar of every page, in any tab, lists it
  with its percent ("Uploading"), from the writer's folder.
- **A lost connection** pauses it ("Upload paused at 42 %") and it goes on by itself when the
  connection is back (it gives up after a while of server errors; the upload stays to go on with).
- **After a reload, another page or a closed tab** the upload's page says "An upload of
  `Family.mrpack` stopped at 42 %" with a Discard button, and the top bar lists it as paused.
  Choosing the same file and uploading goes on from where it stopped: the browser kept the
  upload's ticket (`localStorage`), and checks that the file is the same (its name, its size, the
  SHA-256 of its first MiB, which the ticket names, and of the last MiB the writer has: samples,
  not the whole file) and, for a world, that the parts and player chosen are the same. Another
  file or other choices discard the unfinished upload and start anew; a check that cannot be made
  (no connection, the upload busy in another tab) keeps it. Browsers cannot keep a chosen file
  across a reload, so choosing it again is the one thing asked.
- **Seen from another browser** (or after the browser's storage was cleared) the upload's page
  shows each unfinished upload of its folder with its percent, uploading or paused, and that it
  goes on in the browser that began it; one without news for a day is removed.

![The modpack page after a reload: the top bar's "1 paused" open on the modpack upload at 42
percent, and above the upload form "An upload of Family 2.0.mrpack stopped at 42 %" with Discard
it](docs/screenshots/upload-resume.png)

The steps (POST, JSON answers): `start` (the form's token, the file's name, size and first MiB's
SHA-256, an import's parts and player: all checked as a one-form upload's; at most three unfinished
uploads per server and writer; the room for the whole file kept with every unfinished one's rest,
and never while a one-form upload runs in the same writer) gives a signed **ticket**; `chunk`
(`X-Upload-Ticket`, `X-Upload-Offset`, `X-Chunk-Sha256`) is written only at the offset the writer's
file has and kept only when its SHA-256 matches, else the answer names the offset to go on from;
`status` names the offset and the SHA-256 of the last MiB; `finish` checks the whole file (its size,
its first MiB against the ticket, the person still allowed) and places it exactly as a one-form
upload is placed; `abort` removes it. One step of an upload at a time (a lock on its file; a removal
never takes a file a step holds). The ticket (HMAC-SHA256 with the form secret) binds every step to
the person, the server, its instance and the writer, and holds for a day; an unfinished upload not
written to for a day is removed at the writer's next upload. The room is kept per writer: when
`packs` and `imports` share a disk, `MIN_FREE_MB` is the headroom between them, as for one-form
uploads. Without the script, or in a browser without `crypto.subtle`, the form posts in one body as
before (the browser shows its own progress).

## Mods

A server may load extra mods from [Modrinth](https://modrinth.com) besides its modpack, or without
one, chosen on its mods page (`/s/<id>/mods`) instead of a new modpack upload each time. The page is
there when the deployment sets `MODS_DIR` **and** the host reports a mod target for the server
(`servers-status`'s `"mods": {"loader", "minecraft"}`, [File contracts](#file-contracts)): the host
applies the list, so the portal offers it only where the host says it does.

- **Everyone who sees its modpacks** (`server.packs`: its players and up) sees the list: each mod
  with its page at Modrinth, whether players need it too (Modrinth's `client_side`), its version
  (the newest that fits, or the one chosen), and whether the server runs the list yet (it takes
  changes at its next start or restart). The join page lists the mods players need too, beside the
  modpack.
- **The server's managers and the maintainers** search Modrinth (the most downloaded without
  words), only mods that fit the server's loader and Minecraft version and run on a server, with
  their icon, summary and downloads; they add one (the newest version that fits), remove one, or
  open its versions (`/s/<id>/mods/<project>`, those Modrinth lists for the loader and version)
  to pin one or add it with that version. At most 100 mods. The page comes at once: the most
  downloaded, when Modrinth's answer is not kept, come after it (the script asks for them,
  `?results=1`; without it a link, `?wait=1`), and the search form says "Searching Modrinth…".
  While the list waits for a restart, its managers see "Restart now to apply" (also beside the
  settings that wait for one); while the server sleeps, that it applies when it wakes up.
- **Data packs and plugins:** where the host takes them (`mods.kinds`), the search switches
  between mods and data packs (Modrinth's `project_type:datapack`, versions with the `datapack`
  loader); a Paper or Purpur server (its software as the target's loader) searches plugins
  (`project_type:plugin`, versions for `paper`, `spigot` or `bukkit`, on Purpur `purpur` too).
  Each entry keeps its kind; the list shows a data pack's or plugin's beside its name.
- **Before adding:** a found project's "Add…" opens its page, which lists what its newest
  fitting version needs (Modrinth's `dependencies`, their titles asked in one call): required
  ones come with it (the host installs them), optional ones may be added as well, incompatible
  ones are marked, with a warning when one is on the list. What comes with the modpack the
  server runs is marked "in the modpack" (the projects of its index's files downloaded from
  `cdn.modrinth.com`), an incompatible one with a warning too, and a mod the modpack has already
  says so. Then "Add the newest that fits" or a version.
- **Newer versions:** for the managers, a pinned entry whose newest fitting version (a release,
  else the newest) comes before the pin is marked "Newer: …" (the version), linking to its
  versions. Kept answers cost nothing; at most 10 pins are asked about a page view, each counted
  as one of the person's searches, none after Modrinth or that limit says no.
- **Modpacks from Modrinth:** where the host fetches them (`modpack_fetch`), the pack page links
  the maintainers to Modrinth's Fabric modpacks (`/s/<id>/modpacks`, a search; a modpack's page
  lists its Fabric versions whose primary file at `cdn.modrinth.com` fits `MAX_UPLOAD_MB`, with its
  Minecraft versions and size). "Fetch this version" leaves a signed request (`POST
  /packs/modrinth`, `FETCH.json`); the host downloads and checks the file and places it as an
  upload, checked as any other; the pack page shows the fetch under way and its result.

![The mods page: the list with a data pack and "Newer" marks on pinned entries, then the search
switched to data packs, each found one with "Add…"](docs/screenshots/mods-datapacks.png)

![The mods list on a phone: each row's "Versions" and "Remove…" below its text, at the right
edge](docs/screenshots/mods-phone.png)

![A removal's confirmation opened in the mods list: "Versions" and "Keep it" stay together, the
question below](docs/screenshots/mods-confirm.png)

![A mod's page: what its newest version needs (Fabric API comes with it, Mod Menu optional,
Lithium on the list and incompatible), then its versions](docs/screenshots/mod-needs.png)

![A mod's page on a server whose modpack brings Fabric API and Lithium: both marked "in the
modpack", Lithium's in red with the warning that it does not work with this
one](docs/screenshots/mod-in-modpack.png)

![The same on a phone](docs/screenshots/mod-in-modpack-phone.png)

![A modpack from Modrinth: its Fabric versions with their Minecraft versions and size, each with
"Fetch this version"](docs/screenshots/modpack-fetch.png)

![Modrinth's modpacks: the intro says the fetched one becomes the newest upload and the server
switches to it a few minutes later, after a backup of the world](docs/screenshots/modpacks-intro.png)

![The same on a phone](docs/screenshots/modpacks-intro-phone.png)

![Modrinth's modpacks on a phone: each found one's "Versions" below its text, at the right
edge](docs/screenshots/modpacks-phone.png)

`view` asks Modrinth (`MODRINTH_API`, with a User-Agent naming the portal and its version, and
`MODRINTH_CONTACT` when set; through `HTTPS_PROXY` when the environment names one): at most four
seconds and 1 MB an answer, each answer kept ten minutes, at most 120 calls a minute (Modrinth
allows 300 an address) and 20 calls a minute a person (a kept answer counts for nothing), none while
Modrinth says its limit is reached (429 or `X-Ratelimit-Remaining: 0`, until its reset). Every field
of an answer is checked; an icon is shown only from `https://cdn.modrinth.com/` (the mods pages
alone allow that image source). `control` never calls out: each add or pin form carries the mod's
fields signed by `view` (HMAC with the form secret over the server, its instance, its loader and
Minecraft version, and the fields; twelve hours), so it writes only a mod `view` found fitting, with
the title Modrinth gave. A server whose Minecraft version changed since shows a pin made for the old
one as outdated (the host takes the newest that fits).

## Resource pack

A server's resource pack page (`/s/<id>/resourcepack`, its own tab for its managers and the
maintainers) says what the server offers players now (its own `server.properties` as the host
read it: the pack's address, whether players must accept it; a pack it has that was not chosen
here, from its modpack or an address, is "its own pack") and holds the resource pack's address
fields of `server.properties` (address, SHA-1, must accept; they were on the options page).

Where the host applies one (`servers-status`' `resource_packs`) and the deployment sets
`MODS_DIR`, its managers and the maintainers (`server.mods`, as for the mods) choose **one**
resource pack from Modrinth: the search (`project_type:resourcepack`, the server's Minecraft
version: its mod target's, else the one it runs), then a pack's page with its versions for that
version, each with its file's size ("too large for Minecraft" over 250 MiB, not offered; a file
not at `cdn.modrinth.com` or not a `.zip` is left out). "Choose this version" writes the file
(`POST /server/mods?page=resourcepack`, a signed offer as the mods' are: `control` never calls
out); the page then shows the pack with the host's word (waiting for the host, being checked,
checked and offered from the next start with "Restart now to apply", offered to players, or
refused and why), whether players must accept it and the message of the download question (both
changed in place, kept when another version is chosen), its versions and "Remove…". A chosen pack
replaces the server's own from the next start; removing it brings that back (the host's). Nothing
applies before the next start: Minecraft reads `server.properties` only then.

The server page tells everyone who sees it which pack the server offers and whether players must
accept it when they join (its title and Modrinth's page when it is the chosen one).

![The resource pack page as the owner: the server offers its modpack's own pack now; Fresh
Animations chosen from Modrinth, checked by the host and offered from the next start, with Restart
now to apply, whether players must accept it and their message; the search; the address
fields](docs/screenshots/resourcepack.png)

![The same page on a phone](docs/screenshots/resourcepack-phone.png)

![A pack's versions for Minecraft 1.21.11: the chosen one, one too large for Minecraft, one to
choose](docs/screenshots/resourcepack-versions.png)

![A choice the host refused: the downloaded file is not the one Modrinth
names](docs/screenshots/resourcepack-refused.png)

![The server page as a player: Resource pack Fresh Animations, players must accept it when they
join](docs/screenshots/resourcepack-server.png)

## Mounts

The container paths are the defaults of the environment below; the host paths are examples (`<data>`
the host's data folder, such as `/srv/minecraft/data`, and `<config>` its configuration folder, such
as `/srv/minecraft/config`: name them as you like). Each per-function folder holds a folder per
server (`<folder>/<id>/`: layout v2), which the host makes (root-owned parents, 0755; the `<id>`
folders the portal writes belong to its user); the portal never makes, renames or removes a server's
folder, and builds a path only from a server id the host lists.

| Container path          | Host path (example)              | `view` | `decide` | `packs` | `imports` | `control` | `servers` | `live` |
|-------------------------|----------------------------------|--------|----------|---------|-----------|-----------|-----------|--------|
| `/run/secrets/portal`   | the form secret (a file)         | ro     | ro       | ro      | ro        | ro        | ro        | ro     |
| `/data/servers-status`  | `<data>/servers-status`          | ro     | ro       | ro      | ro        | ro        | ro        | ro     |
| `/data/people`          | `<config>/people` (a folder)     | ro     | ro       | –       | –         | ro        | ro        | ro     |
| `/data/requests`        | `<data>/signup`                  | **rw** | ro       | –       | –         | ro        | –         | –      |
| `/data/decisions`       | `<data>/signup-decisions`        | ro     | **rw**   | –       | –         | ro        | –         | –      |
| `/data/status`          | `<data>/signup-status`           | ro     | –        | –       | –         | –         | –         | ro     |
| `/data/packs`           | `<data>/packs`                   | ro     | –        | **rw**  | –         | –         | –         | ro     |
| `/data/applied`         | `<data>/applied` (optional)      | ro     | –        | –       | –         | –         | –         | ro     |
| `/data/imports`         | `<data>/imports`                 | ro     | –        | –       | **rw**    | –         | –         | –      |
| `/data/import-status`   | `<data>/import-status`           | ro     | –        | –       | ro        | –         | –         | ro     |
| `/data/control`         | `<data>/control` (flat)          | –      | –        | –       | –         | **rw**    | –         | –      |
| `/data/control-status`  | `<data>/control-status` (flat)   | ro     | –        | ro      | –         | ro        | –         | ro     |
| `/data/backups`         | `<data>/world-backups`           | ro     | –        | –       | –         | –         | –         | ro     |
| `/branding`             | `<config>/branding`              | ro     | –        | –       | –         | –         | –         | –      |
| `/data/profiles`        | `<data>/profiles` (optional)     | **rw** | –        | –       | –         | ro        | –         | –      |
| `/data/server-requests` | `<data>/server-requests` (flat)  | –      | –        | –       | –         | –         | **rw**    | –      |
| `/data/mods`            | `<data>/mods` (optional)         | ro     | –        | –       | –         | **rw**    | –         | –      |
| `/data/server-logs`     | `<data>/server-logs` (optional)  | ro     | –        | –       | –         | –         | –         | ro     |
| `/data/server-stats`    | `<data>/server-stats` (optional) | ro     | –        | –       | –         | –         | –         | ro     |
| `/data/policy`          | `<data>/policy` (optional)       | **rw** | ro       | ro      | ro        | ro        | ro        | ro     |
| `/data/portal`          | `<data>/portal` (optional)       | **rw** | –        | –       | –         | –         | –         | –      |

**rw** means the mode writes inside the servers' folders (`<data>/signup/<id>/`, …), never the
parent. `live` (optional) reads its folders only to see them change and to read the log's
append-only tail; it writes nothing. Every mode reads `servers-status` (which servers there are,
their instances, owners and managers, whether the portal may write, and for `servers` the limits,
the deleted servers and the lifecycle requests' states); `view`, `decide`, `control` and `servers`
read `people.json` (the managers' and owners' groups, and for `servers` whom a grant or transfer may
name; packs and imports are the maintainers' alone, by the headers). `servers` writes only the flat
`server-requests` folder (25565, 0750), like `control` its own. `decide` reads the requests (to
decide on what the page showed); `control` reads the sign-ups (who is on a server's whitelist);
`packs` reads `CURRENT.txt` in the server's packs folder (to never delete the server's pack) and,
optionally, the control status (to refuse a software or version older than the world; without it the
host alone refuses it); `imports` reads the host's status (to cancel only an import that waits, and
to count those not finished); `control` reads the host's control status (to start only a server that
does not run, and to count the requests not finished). The statuses are the host's alone, in folders
of their own that no container writes: none can report an import done or a server online. `view`
reads the world backups for their download (the host makes them readable by the portal's user).
`people.json` is mounted as its folder, so the host's atomic replace of the file is seen without a
restart. The folders a mode writes must belong to the user it runs as (25565, the image's default).
The optional profiles folder (`PROFILES_DIR`, flat, 25565, 0750) holds `profiles.json`, which `view`
writes and `control` reads (the names that let a person start a server). The optional portal folder
(`PORTAL_DB`, 25565, 0700) holds the portal's SQLite database (with its `-wal` and `-shm` files),
mounted in `view` alone; the optional policy folder (`POLICY_FILE`, 25565, 0750) holds the policy
snapshot `view` writes and every other mode (and the engine) reads ([Roles and
permissions](#roles-and-permissions)). The optional mods folder (`MODS_DIR`, a folder per server the
host makes, 25565, 0750) holds each server's `mods.json`, which `control` writes and `view` and the
host read ([Mods](#mods)). The root file system can be read-only (`read_only: true`); nothing else
is written, no `/tmp` needed (gunicorn's worker heartbeat goes to `/dev/shm`, the tmpfs every
container has). No network egress is needed: each container joins a network with the proxy alone
(but `view`'s lookup of a profile's new Minecraft name at Mojang, with `PROFILES_DIR` and
`MOJANG_CHECK=1`: [People and roles](#people-and-roles); and `view`'s search at Modrinth's API with
`MODS_DIR`: [Mods](#mods)).

## Environment

| Variable                            | Default                              | What                                                                                                             |
|-------------------------------------|--------------------------------------|------------------------------------------------------------------------------------------------------------------|
| `MODE`                              | `view`                               | `view`, `decide`, `packs`, `imports`, `control`, `servers`, or `engine` ([Docker backend](#docker-backend))      |
| `SECRET_FILE`                       | `/run/secrets/portal`                | the form secret, at least 32 characters, the same for all six                                                    |
| `SERVERS_STATUS_FILE`               | `/data/servers-status/status.json`   | the servers job's status: the servers, their instances and roles                                                 |
| `PEOPLE_FILE`                       | `/data/people/people.json`           | the host's people: their groups (and Minecraft names)                                                            |
| `REQUESTS_DIR`                      | `/data/requests`                     | the requests, `<id>/requests.json` (`view` writes)                                                               |
| `DECISIONS_DIR`                     | `/data/decisions`                    | the decisions, `<id>/decisions.json` (`decide` writes)                                                           |
| `SIGNUP_STATUS_DIR`                 | `/data/status`                       | the whitelist job's status, `<id>/status.json`: the names' accounts                                              |
| `PACKS_DIR`                         | `/data/packs`                        | the uploaded packs and `CURRENT.txt`, in `<id>/`                                                                 |
| `APPLIED_DIR`                       | (none)                               | the pack job's applied folders, `<id>/.failed`                                                                   |
| `IMPORTS_DIR`                       | `/data/imports`                      | the world archives and their requests, in `<id>/` (`imports` writes)                                             |
| `IMPORT_STATUS_DIR`                 | `/data/import-status`                | the import job's status, `<id>/status.json`: each import's state                                                 |
| `CONTROL_DIR`                       | `/data/control`                      | the control requests of every server (`control` writes)                                                          |
| `CONTROL_STATUS_FILE`               | `/data/control-status/status.json`   | the control job's status: the servers, players, requests                                                         |
| `BACKUPS_DIR`                       | `/data/backups`                      | the world backups, in `<id>/` (`view` lists and serves them)                                                     |
| `SERVER_REQUESTS_DIR`               | `/data/server-requests`              | the lifecycle requests of every server (`servers` writes)                                                        |
| `RESERVED_SERVERS`                  | (none)                               | names no new server may take besides the built-in ones (File contracts), comma-separated                         |
| `REPLACE_EMPTY_MINUTES`             | `3`                                  | how long the running server must have been empty before anyone may stop it for another (`control`, `view`)       |
| `STARTS_PER_HOUR`                   | `3`                                  | starts a person may ask for an hour (each server's apart)                                                        |
| `READ_ONLY`                         | `0`                                  | `1`: every page read-only, no form taken (maintenance, a migration)                                              |
| `SERVERS`                           | `main`                               | the servers shown (read-only) while `servers-status` is missing                                                  |
| `BRANDING_DIR`                      | `/branding`                          | the icon: `icon.png`, `icon.svg` or `favicon.ico`, the first there                                               |
| `PLAYER_GROUPS`                     | (`FAMILY_GROUP`)                     | the players' groups, comma-separated: each uses the portal and asks to be let in                                 |
| `ADMIN_GROUPS`                      | (`MAINTAINER_GROUP`)                 | the maintainers' groups, comma-separated: each runs every server                                                 |
| `FAMILY_GROUP`                      | `family`                             | the players' group while `PLAYER_GROUPS` is not set                                                              |
| `GROUP_NOUN`                        | `friends`                            | what the pages call the players, read without an article (`family`, `members`)                                   |
| `MAINTAINER_GROUP`                  | `maintainers`                        | the maintainers' group while `ADMIN_GROUPS` is not set                                                           |
| `HEADER_USER`                       | `Remote-User`                        | the proxy's header with the person's name                                                                        |
| `HEADER_GROUPS`                     | `Remote-Groups`                      | the proxy's header with their groups (comma-separated)                                                           |
| `HEADER_EMAIL`                      | `Remote-Email`                       | the proxy's header with their mail address                                                                       |
| `HEADER_NAME`                       | `Remote-Name`                        | the proxy's header with the name to show (optional; else the person's name)                                      |
| `PROFILES_DIR`                      | (none: not kept)                     | the people's own Minecraft names, `profiles.json` (`view` writes, `control` reads)                               |
| `POLICY_FILE`                       | (none: no grants)                    | the policy snapshot, Casbin's grant lines (`view` writes, every mode reads; [Roles](#roles-and-permissions))     |
| `PORTAL_DB`                         | (none: no grants)                    | `view` alone: the portal's SQLite database of the grants (needs `POLICY_FILE`)                                   |
| `LOCAL_ACCOUNTS`                    | `0`                                  | `1`: the portal's own accounts with passkeys, beside `oidc` ([Local accounts](#local-accounts))                  |
| `OIDC_NAME`                         | (the issuer's host)                  | `LOCAL_ACCOUNTS=1`: the issuer's name on the sign-in page's button                                               |
| `PASSWORD_MIN`                      | `12`                                 | `LOCAL_ACCOUNTS=1`: a local account's password's least length (12 at least)                                      |
| `SMTP_HOST`                         | (none: no mail)                      | `LOCAL_ACCOUNTS=1`, `view`: the mail server for verification and sign-in links                                   |
| `SMTP_PORT`                         | `587` (`465` with `tls`)             | its port                                                                                                         |
| `SMTP_SECURITY`                     | `starttls`                           | `starttls` or `tls` (implicit); the server's certificate is checked                                              |
| `SMTP_USER`                         | (none: no login)                     | its login name                                                                                                   |
| `SMTP_PASSWORD_FILE`                | `/run/secrets/smtp`                  | a file with its password (with `SMTP_USER`)                                                                      |
| `SMTP_FROM`                         | (none)                               | the sender's address (with `SMTP_HOST`)                                                                          |
| `OAUTH2_DISCORD_CLIENT_ID`          | (none: no Discord)                   | `LOCAL_ACCOUNTS=1`, `view`: the Discord application's client id ([Local accounts](#local-accounts))              |
| `OAUTH2_DISCORD_CLIENT_SECRET_FILE` | (none)                               | a file with its client secret (else `OAUTH2_DISCORD_CLIENT_SECRET`)                                              |
| `OAUTH2_DISCORD_REDIRECT_URI`       | `<PUBLIC_URL>/auth/discord/callback` | the redirect URI registered at Discord, when another than the portal's own                                       |
| `MODS_DIR`                          | (none: no mods pages)                | the servers' extra mods, `<id>/mods.json` (`control` writes, `view` reads; [Mods](#mods))                        |
| `SERVER_LOGS_DIR`                   | (none: no log shown)                 | the host's redacted log files, `<id>/latest.json`, `<id>/failure.json` (`view` reads; [Logs](#logs))             |
| `SERVER_FILES_DIR`                  | (none: no files page)                | the host's copy of the allowed files, `<id>/index.json`, `tree/` (`view`, `control` read; [Files](#files))       |
| `SERVER_STATS_DIR`                  | (none: no usage shown)               | the host's samples of each server's usage, `<id>/stats.json` (`view` reads; [Usage](#usage))                     |
| `MODRINTH_API`                      | `https://api.modrinth.com/v2`        | Modrinth's API, which `view` searches (an `https://` address)                                                    |
| `MODRINTH_CONTACT`                  | (none)                               | a contact (a mail address or URL) added to the User-Agent of `view`'s calls to Modrinth                          |
| `MCLOGS_API`                        | (none: no sharing)                   | mclo.gs API where `view` shares a log on request, `https://api.mclo.gs` ([Logs](#logs))                          |
| `MOJANG_CHECK`                      | `1`                                  | `1`: a profile's new Minecraft name must be one Mojang knows; `0`: no lookup (an offline install)                |
| `RESERVED`                          | (none)                               | Minecraft names always let in on main (optional), comma-separated                                                |
| `MAX_FRIENDS`                       | `3`                                  | pending requests for friends a person may have (per server)                                                      |
| `MAX_PER_DAY`                       | `5`                                  | requests a person may make a day (per server)                                                                    |
| `MAX_UPLOAD_MB`                     | `256`                                | a pack's largest size (MB, 10^6 bytes)                                                                           |
| `MIN_FREE_MB`                       | `512`                                | the space an upload must leave free on its folder's disk                                                         |
| `UPLOAD_SECONDS`                    | `1800`                               | the time an upload may take                                                                                      |
| `MAX_IMPORT_MB`                     | `4096`                               | a world's archive's largest size (MB, 10^6 bytes)                                                                |
| `IMPORT_SECONDS`                    | `7200`                               | the time a world's upload may take                                                                               |
| `MAX_CONNECTIONS`                   | `32`                                 | connections served at once (more wait in the queue)                                                              |
| `LIVE`                              | `0`                                  | `1`: `view`'s pages open the live stream (the proxy sends `/live` to the `live` container)                       |
| `LIVE_CONNECTIONS`                  | `64`                                 | `live`: streams held at once (a thread each; more: 503 and the pages poll)                                       |
| `LIVE_PER_PERSON`                   | `6`                                  | `live`: a person's streams at once (their tabs; more: 429 and those tabs poll)                                   |
| `LIVE_SECONDS`                      | `300`                                | `live`: how long a stream lasts before the browser opens it again (at least 30)                                  |
| `PORT`                              | `8080`                               | the port                                                                                                         |
| `TITLE`                             | `Minecraft`                          | the name in the header and the tab                                                                               |
| `SIGN_OUT_URL`                      | (none: no link)                      | the header's sign-out link, an `https://` address (see below)                                                    |
| `USER_DOMAIN`                       | (none)                               | a `Remote-User` of `<name>@<USER_DOMAIN>` is `<name>` (see below)                                                |
| `AUTH_MODE`                         | `proxy`                              | `proxy`: the proxy's headers; `oidc`: the portal's own OpenID Connect sign-in ([Sign-in](#sign-in))              |
| `PUBLIC_URL`                        | (none)                               | `oidc`: the portal's own `https://` address, no path (the redirect URI is `<PUBLIC_URL>/auth/callback`)          |
| `OIDC_ISSUER`                       | (none)                               | `oidc`: the issuer, an `https://` address (its discovery at `/.well-known/openid-configuration`)                 |
| `OIDC_CLIENT_ID`                    | (none)                               | `oidc`: the portal's client id at the issuer                                                                     |
| `OIDC_CLIENT_SECRET_FILE`           | `/run/secrets/oidc`                  | `oidc`: a file with the client's secret (`view` alone)                                                           |
| `OIDC_SCOPES`                       | `openid profile email groups`        | `oidc`: the scopes asked for (`openid` among them)                                                               |
| `OIDC_USER_CLAIM`                   | `preferred_username`                 | `oidc`: the claim with the person's name (`USER_DOMAIN` applies)                                                 |
| `OIDC_GROUPS_CLAIM`                 | `groups`                             | `oidc`: the claim with their groups (a list, or a comma-separated text)                                          |
| `OIDC_ALGORITHM`                    | `RS256`                              | `oidc`: the ID token's signature: `RS256` (the issuer's keys) or `HS256` (the client secret, 32+ chars)          |
| `SESSION_HOURS`                     | `12`                                 | `oidc`: how long a sign-in holds                                                                                 |
| `SERVER_BACKEND`                    | `files`                              | `files`: the host's jobs do the servers' work; `docker`: the portal's engine ([Docker backend](#docker-backend)) |

A wrong setting stops the container at its start (exit 2, the reason on stderr), also one of
0.4's single-server files (`REQUESTS_FILE`, `DECISIONS_FILE`, `STATUS_FILE`,
`IMPORT_STATUS_FILE`: replaced by the folders above).

`SIGN_OUT_URL` is a plain link (GET), at most 2048 printable ASCII characters without spaces;
for Authelia, for example, its logout with the way back, URL-encoded:
`https://auth.example.org/logout?rd=https%3A%2F%2Fportal.example.org%2F`. `USER_DOMAIN` is for a
sign-in whose users are mail addresses: the name the portal keeps (tokens, `by`,
`requested_by`) is the part before `@<USER_DOMAIN>`; any other address is refused.

## People and roles

Who a person is comes from the proxy's forward authentication, in four headers whose names are
settings: the person's name (`HEADER_USER`, default `Remote-User`), their groups, comma-separated
(`HEADER_GROUPS`, `Remote-Groups`), their mail address (`HEADER_EMAIL`, `Remote-Email`, kept with a
sign-up) and the name to show (`HEADER_NAME`, `Remote-Name`, optional). The portal reads those four
alone: a client's copy of any other header changes nothing, and the proxy must replace the
client's copies of these four (Traefik's `forwardAuth` does so for its `authResponseHeaders`). A
header name is letters, digits and `-` (gunicorn drops headers with `_`), four different ones, none
of the request's own (`Host`, `Cookie`, `Authorization`, `X-Real-Ip`, …).

Roles come from groups, each setting a comma-separated list: a person in any of `ADMIN_GROUPS` is a
maintainer, in any of `PLAYER_GROUPS` a player (both may hold). Unset, they are the single
`MAINTAINER_GROUP` and `FAMILY_GROUP` of before (defaults `maintainers` and `family`), so a
deployment that sets those keeps working unchanged. The same lists decide in `people.json`
(whether an owner is still a maintainer, a manager still a player, whom a grant or a transfer may
name).

For Authelia (its defaults, nothing to set) or oauth2-proxy (its `X-Auth-Request-*` headers, with
`--set-xauthrequest` and Traefik's `authResponseHeaders` listing them):

```yaml
environment:
  # Authelia: the defaults; only the groups differ here.
  ADMIN_GROUPS: admins,minecraft-admins
  PLAYER_GROUPS: family,friends
---
environment:
  # oauth2-proxy
  HEADER_USER: X-Auth-Request-User
  HEADER_GROUPS: X-Auth-Request-Groups
  HEADER_EMAIL: X-Auth-Request-Email
  HEADER_NAME: X-Auth-Request-Preferred-Username
  ADMIN_GROUPS: minecraft-admins
  PLAYER_GROUPS: minecraft
```

**Minecraft names.** A person's Minecraft names let them start a server on whose whitelist one of
them is (the roles at the top). Two sources:

- the host's `people.json` (`minecraft`, [File contracts](#file-contracts)): the deployment's own
  list, from its user directory;
- the person's own profile page (`/profile`), when the deployment sets `PROFILES_DIR` (a folder
  `view` writes and `control` reads, [Mounts](#mounts)): up to five names, each checked
  (`[A-Za-z0-9_]{3,16}`), held by one person alone, and with `MOJANG_CHECK=1` (the default) looked
  up at Mojang's public profile API first (three seconds at most, kept a while; `view` then needs a
  way out to `api.mojang.com`, directly or through the proxy `HTTPS_PROXY` names). An offline
  install sets `MOJANG_CHECK=0`.

**Merge rule: the host's file wins.** Where `people.json` names any Minecraft name for a person,
those are their names: the profile page shows them (a maintainer changes them) and takes no
change, and a profile saved before is passed over. Elsewhere the profile's names count, more
narrowly than the host's (a person names them themselves, and nothing proves the account is
theirs): only for a sign-up the person made themselves (for themselves or as a friend's, such as
a second account), never for another person's sign-up nor a `RESERVED` name, and not once the
host gives the name to another person. A profile's names never put anyone on a whitelist; that
stays a sign-up's approval. The Join page offers the person's first name. Without `PROFILES_DIR`
the profile page shows the host's names alone, as before.

![The profile page: name, account, mail address and role on the portal, then the Minecraft names
the host's people.json gives the person](docs/screenshots/profile.png)

## Roles and permissions

Every page and every writer (and the docker backend's engine) asks one question, `allowed(person,
permission, server)` (`policy.py`), answered by [Casbin](https://casbin.org/) (`pycasbin`,
Apache-2.0, pinned with its dependencies in `requirements.txt`, Dependencies). Casbin is a small, well-known
authorization library; the portal uses its standard model **RBAC with domains**: a domain is a
server of one instance (`<id>:<instance>`, so a server made again under an old name starts with
no grants) or `*` for the portal as a whole. The model (`rbac_model.conf`) and the roles'
permissions (`rbac_policy.csv`, `p, <role>, *, <permission>`) are fixed and ship in the package:
there are no custom roles, and nothing a deployment writes can change what a role may do.

| Permission               | Least role     | What                                               |
|--------------------------|----------------|----------------------------------------------------|
| `server.view`            | viewer         | the server page                                    |
| `server.packs`           | player         | the modpack page, its downloads, the mods' list    |
| `server.join`            | player         | the sign-up page, a sign-up                        |
| `server.start`           | player         | a start (a player's once on its whitelist)         |
| `server.stats`           | player         | the usage: CPU, memory, ticks per second           |
| `server.stop`            | moderator      | a stop, also of the running server for this one    |
| `server.restart`         | moderator      | a restart                                          |
| `server.settings`        | manager        | the settings                                       |
| `server.players`         | moderator      | kick, ban, pardon (owners, admins: IP bans, reset) |
| `server.ops`             | manager        | operator rights given and taken                    |
| `server.mods`            | manager        | the extra mods changed                             |
| `server.signups`         | manager        | the sign-ups' decisions, a name let in at once     |
| `server.backups`         | moderator      | the backups page, a download, a backup now         |
| `server.title`           | manager        | the title                                          |
| `server.access`          | manager        | the access page                                    |
| `server.log`             | moderator      | the log: a failure's lines, the log page           |
| `server.log.share`       | manager        | the log shared at mclo.gs, taken down again        |
| `server.console`         | manager        | the console: any command, or the managers' list    |
| `server.backups.restore` | owner          | a restore                                          |
| `server.packs.upload`    | owner          | a modpack uploaded or deleted                      |
| `server.import`          | owner          | a world imported or its import cancelled           |
| `server.worlds`          | owner          | a new world, the Nether or the End reset           |
| `server.files`           | owner          | the files page (allowlisted folders)               |
| `server.duplicate`       | owner          | a new server as its copy, world and all            |
| `server.tier`            | owner          | the memory tier                                    |
| `server.delete`          | owner          | the deletion                                       |
| `server.grants`          | owner          | manager, moderator, player, viewer given there     |
| `server.transfer`        | admin          | the host's owner handed over                       |
| `server.backups.final`   | admin          | the last backup before a deletion                  |
| `servers.create`         | admin (global) | a new server                                       |
| `servers.undelete`       | admin (global) | the deleted servers, an undeletion                 |
| `roles.manage`           | admin (global) | the global roles (`/roles`)                        |
| `accounts.invite`        | admin (global) | a local account made or invited again              |
| `accounts.manage`        | admin (global) | local accounts renamed, disabled, removed          |

The roles from the most to the least: admin, owner, manager, moderator, player, viewer. Each role
holds the permissions of the roles below it. A **moderator** keeps a server running for the others
(start, stop, restart, its log, kick and ban, a backup now and its download) without its settings,
operators, mods, sign-ups, console or access page. The rules Casbin's model cannot say stay in
the portal's own code around it:

- **Admins** come from `ADMIN_GROUPS` alone (by the sign-in and, while `people.json` is there, by
  it too, so a former admin's session changes nothing) and are never granted in the portal.
- **Host-managed servers** (`"kind": "role"`, such as `main`) are managed by the admins alone:
  owner, manager and moderator are refused when granted there and ignored when found (also the
  host's `managers` of such a server).
- **The identity provider's people** keep their groups' roles: `ADMIN_GROUPS` are admins,
  `PLAYER_GROUPS` global players; the host's `owner` and `managers` in `servers-status` keep
  counting as before (read as they are, no migration needed: the portal kept no grants of its own
  before), the managers while players by the headers and `people.json` and not in `stale_grants`.
- **Granting**: an admin grants owner, manager, moderator, player and viewer on a server and player
  or viewer globally; a server's owner grants manager, moderator, player and viewer on it. The same
  rule takes a grant back. A grant names a person of `people.json`.
- **Local accounts** ([Local accounts](#local-accounts)) are never admins and never hold a global
  role: only per-server ones (a global grant to one is refused, and ignored if found).

**Where the grants live.** Three pieces, each with one writer:

| Piece                                | What                                                                | Written by                                                | Read by                                                 |
|--------------------------------------|---------------------------------------------------------------------|-----------------------------------------------------------|---------------------------------------------------------|
| the model and the roles' permissions | `rbac_model.conf`, `rbac_policy.csv` in the package                 | nobody (the image)                                        | every mode                                              |
| the database (`PORTAL_DB`, SQLite)   | the grants with who gave them and when                              | `view` alone, one transaction per change                  | `view` alone (no other container mounts it)             |
| the policy snapshot (`POLICY_FILE`)  | the grants as Casbin's lines alone: `g, <person>, <role>, <domain>` | `view`, after each change (beside it, renamed into place) | every mode and the engine, loaded again when it changes |

Roles are given on a server's access page (owner, manager, moderator, player, viewer) and on
`/roles` (the admins: the global player and viewer, and an overview of every server's, each taken
back there too, back to `/roles`). Both forms post to `view`
(`/roles/grant`, `/roles/revoke`): no new route at the proxy. Without `PORTAL_DB` and `POLICY_FILE`
nothing is granted in the portal and everything works as before: the groups and the host's
`servers-status` decide, and a manager's grant goes to the host as a lifecycle request.

**Changes from before** (the same groups, a few rights moved to fit the roles): managers no longer
restore backups (owners and admins do); nobody manages a host-managed server but the admins (its
`managers` count for nothing); an admin must be one in `people.json` too wherever it is there (as
the self-service pages already required); admins may sign up like players.

## Sign-in

Two ways, by `AUTH_MODE`:

- **`proxy`** (the default): a reverse proxy with forward authentication signs people in and passes
  who they are in headers ([People and roles](#people-and-roles)); the routes and examples in
  [Routes](#routes) and [Deployment](#deployment).
- **`oidc`**: the portal signs people in itself at an OpenID Connect issuer (Authelia, Keycloak,
  Authentik, Zitadel, Dex, …), with no forward authentication. The proxy then only terminates TLS
  and routes the paths to the six containers as before, none behind a sign-in middleware (and none
  need their headers stripped: the portal reads none of them in this mode).

With `oidc`, `/signin` (the front page's Sign in, and every page asked for without a session) goes
to the issuer: the authorization code flow with PKCE (S256), a random state and nonce, kept for ten
minutes in a cookie of their own. `/auth/callback` checks the state against that cookie, exchanges
the code at the token endpoint (client authentication `client_secret_basic`), and checks the ID
token whole: its signature by the one algorithm configured (`OIDC_ALGORITHM`: RS256 by a key of the
issuer's JWKS, 2048 bits at least, the default; or HS256 with the client secret, of at least 32
characters; any other, `none` among them, is refused), `iss` (the configured issuer exactly), `aud`
(the client id alone: a token for other audiences too is refused; `azp`, when there, the client id),
`exp` and `iat` (finite numbers, a minute's leeway), `nbf` when there (the same), `nonce` and `sub`.
The person's claims are the ID token's and, when the issuer has a userinfo endpoint, the userinfo's
over them (the same `sub`): the name from `OIDC_USER_CLAIM` (after `USER_DOMAIN`, the same rule as
`Remote-User`: a name the portal cannot use is no sign-in), the groups from `OIDC_GROUPS_CLAIM`,
`email` and `name`. The portal keys everything on that name (`people.json`, owners, managers,
sign-ups), so the user claim must be one the person cannot change at the issuer and the issuer never
hands to another person (a login name, as Authelia's `preferred_username`; not a display name, nor a
mail address people may change). Roles are then as in [People and roles](#people-and-roles)
(`ADMIN_GROUPS`, `PLAYER_GROUPS`, `people.json`).

The session is a cookie, `__Host-portal-session` (`Secure`, `HttpOnly`, `SameSite=Lax`, `Path=/`, no
`Domain`), signed with a key made of the form secret, so all six containers read it (the writers
need `AUTH_MODE=oidc` and the form secret alone; `view` the whole client). It holds the name,
groups, mail address and name to show, and lasts `SESSION_HOURS` from the sign-in: the groups are
those of the sign-in until then (a maintainer's actions are still checked against `people.json` on
every request, so a former maintainer changes nothing once the host's file drops them). The cookie
is not kept on the server: signing out removes it in the browser; a copy taken from the browser
stays valid until it ends (choose `SESSION_HOURS` accordingly). Sign out is a form in the top bar (a
POST with the person's token, from the page itself); `/signout` removes the cookie and goes to the
issuer's `end_session_endpoint` (with `id_token_hint` and the way back to `PUBLIC_URL`), or to the
front page when the issuer has none.

Every answer of the issuer is read over HTTPS, without redirects, within five seconds and at most
256 KB; the discovery and the keys are kept an hour (the keys fetched again for an unknown key id,
at most once a minute). `view` therefore needs a way out to the issuer (directly or through the
proxy `HTTPS_PROXY` names); the writers need none.

At the issuer, register a confidential client with the redirect URI
`https://portal.example.org/auth/callback`, the grant type `authorization_code`, PKCE (S256), the
scopes above and, for the logout, the post-logout redirect URI `https://portal.example.org/`. With
Authelia, for example:

```yaml
identity_providers:
  oidc:
    clients:
      - client_id: minecraft-portal
        client_name: Minecraft
        client_secret: '$pbkdf2-sha512$...'      # the hash of the secret in OIDC_CLIENT_SECRET_FILE
        authorization_policy: two_factor
        redirect_uris: [https://portal.example.org/auth/callback]
        post_logout_redirect_uris: [https://portal.example.org/]
        scopes: [openid, profile, email, groups]
        require_pkce: true
        pkce_challenge_method: S256
        token_endpoint_auth_method: client_secret_basic
```

and the portal's shared environment (the client secret a file like the form secret, mounted in
`view`):

```yaml
environment:
  AUTH_MODE: oidc
  PUBLIC_URL: https://portal.example.org
  OIDC_ISSUER: https://auth.example.org
  OIDC_CLIENT_ID: minecraft-portal
  ADMIN_GROUPS: admins
  PLAYER_GROUPS: family,friends
```

### Local accounts

For people without an account at the identity provider (friends of the group), the portal keeps
accounts of its own, signed in with a passkey, a password or a mailed link: `LOCAL_ACCOUNTS=1`, with
`AUTH_MODE=oidc` only (never with the proxy's headers, which another sign-in sets), `PORTAL_DB` in
`view` and `POLICY_FILE` everywhere ([Roles and permissions](#roles-and-permissions)). The portal
then does all sign-in itself: `/signin` offers "Sign in with *the issuer*" (`OIDC_NAME`,
`/signin/oidc`) for the members and the friends' ways below, every way as the same full-width
button in one column (Discord's with its own symbol, white on its Blurple, as Discord's brand
guidelines have it).

![The sign-in page: Sign in with Example ID for the members, then for invited friends Sign in with
a passkey, Sign in with Discord in Discord's colour with its logo, the password form and the mailed
link's form, every button the same size](docs/screenshots/signin.png)

![The same sign-in page at phone width in dark mode: the cards fill the width, the buttons stay
one column of equal buttons](docs/screenshots/signin-phone-dark.png)

- **Accounts** (`/accounts`, the admins: `accounts.invite`, `accounts.manage`): a friend is made
  with a name and the servers they play on (the player's role there, in the same transaction), and
  gets an id `local.<name>-<32 hex>` that is never given again and that no name of the issuer may
  take (such a sign-in is refused). The page lists every account with who made it, its passkeys,
  its invite and its last sign-in; it renames, disables or enables, removes (with its roles), and
  revokes its passkeys. Local accounts hold per-server roles alone (given here or on a server's
  Access page, by its owners too) and never an admin's or a global one.
- **Invites**: a random token of 256 bits, shown once as a link (`/invite?t=…`; the admin sends it
  themselves: no mail), kept as its SHA-256 alone, valid seven days, used up by one registration,
  revocable, replaced by a new one; disabling the account or revoking its passkeys takes it too. A
  new invite is also how a lost passkey is replaced: the passkey made through it replaces the
  account's others and ends its sessions.
- **Three ways to sign in, in this order**, all through the same invite and the same new invite
  when one is lost:
  1. **A passkey** (the default, offered first on the invite page): nothing to guess, phish or
     reuse, nothing secret kept by the portal (only public keys). The registration asks for a
     discoverable credential with user verification (a fingerprint, a face, a PIN), ES256 or
     RS256, attestation `none` (the invite vouches for the person, not the authenticator's make).
  2. **A password** (set through the invite instead, or later on the profile: a first one within
     ten minutes of a sign-in, so a session alone never adds a lasting way in), with the account's
     login name (shown on the invite page and the profile). It is kept as an **argon2id** hash
     (argon2-cffi: the reference implementation's maintained bindings, pinned, with musl wheels;
     its defaults, RFC 9106's second option: 64 MiB, 3 passes, 4 lanes), made again with the
     hasher's parameters at the next sign-in when they change. The policy, checked when a password
     is set: at least `PASSWORD_MIN` characters (12 at least), not one of the 10,000 most common
     passwords (a list bundled with the image, SecLists' MIT list: no lookup leaves the portal),
     also with digits or symbols around it, not containing the login name, a word of the name or
     the site's name, not a short run repeated; the form says which rule a password broke. A
     strength estimator such as zxcvbn is not used: its Python port is not kept up, and length
     plus the list carries most of its value. Ten failed passwords lock the account, twenty lock
     the client, for a quarter of an hour (with the right password too, and the same answer as any
     failure; an unknown login name is checked against a dummy hash, so it takes as long).
     **An authenticator app** (TOTP, RFC 6238, standard library) may be added on the profile, and
     the profile recommends it: then a password sign-in asks for a code next (each code counts
     once, its step is kept); adding or removing it needs the password, and ends the account's
     other sessions. The account lockout lets someone who knows a login name keep its password
     sign-in locked (a deliberate trade-off against guessing; a passkey or link still works).
  3. **A sign-in link by mail**, last and only when the deployment sets `SMTP_HOST`: to an address
     the account has verified (the admin gives one when making the account, or the friend on the
     profile with their password; a link verifies it first). A link is random (256 bits), kept as
     its SHA-256, bound to the account and its address, valid 15 minutes, used once (its page is a
     button: a mail program's preview does not use it); at most five a client and three an address
     an hour; the answer is the same whether an account has the address or not (the link is made
     and mailed apart from the answer, so it takes as long); a new link leaves the earlier ones
     valid.

  4. **Discord** (or another OAuth2 provider; Discord is the one preset), when the deployment sets
     `OAUTH2_DISCORD_CLIENT_ID` and its secret: for invited friends alone, never an open sign-up.
     A friend links their Discord account while accepting the invite ("Link my Discord account",
     a form of the invite's page: no other site can link a visitor's Discord account to an invite)
     or later from their profile with their password (as every change of the sign-in methods; an
     account without a password links through a new invite); then "Sign in with Discord" signs
     them in, as a passkey does (no authenticator code after it). Discord is plain
     OAuth2: the authorization code flow with PKCE (S256) and a random state, kept with the flow's
     purpose in a signed cookie of ten minutes and used once; the scope `identify` alone; the code
     exchanged once, the access token used once for `GET /users/@me` and never kept. The portal
     keeps Discord's stable user id alone (never the username or a mail address, which people
     change), one per account and one account per id. An id linked to no account signs nobody in.
     A link made from the profile is bound to the session that began it (its account and sign-in
     generation) and ends the account's other sessions; the friend or an admin unlinks it, and
     that ends the account's sessions too.
     At most thirty starts and answers a client a minute.

     At Discord (Developer Portal, the application, OAuth2): add the redirect URI
     `https://portal.example.org/auth/discord/callback` (the portal's `PUBLIC_URL` with
     `/auth/discord/callback`; `OAUTH2_DISCORD_REDIRECT_URI` when another one is registered), and
     give the portal the application's client id and secret. Nothing else of the application is
     used (no bot, no other scope).

  The accounts page shows each account's methods and revokes each one (its passkeys, its password
  with its authenticator, its authenticator, its address, its Discord link); a revocation ends its
  sessions and the sign-in links still waiting.
- **The checks** (`webauthn.py`, standard library only, tested with a fake authenticator and RFC
  6979's known answers): the challenge from a signed cookie of five minutes, each taken once; the
  client data's type, the exact origin (`PUBLIC_URL`) and no cross-origin; the RP ID hash of
  `PUBLIC_URL`'s host; user presence and verification; the signature by the stored key; the
  signature counter (one that does not grow, unless both are 0, is refused as a clone); the user
  handle the account's; credential ids unique. At most ten passkey sign-ins and thirty invite pages
  a minute per client; five failed sign-ins from one client lock the account there for a quarter
  of an hour (with the same answer as any failure). The challenges taken are kept in the database.
- **Sessions**: the same signed `__Host-` cookie, marked as a local account's, with the account's id
  and generation alone, `SESSION_HOURS` long; sign-out ends it at the portal. A disabling, a
  revocation of its passkeys or a new passkey counts the generation up: `view` reads the database
  on every request, and the other containers (which never see the database) find the account's
  grants in the policy snapshot under `<id>:<generation>` only, and none for a disabled or removed
  account, so an older session is refused everywhere at once.
- **The script**: WebAuthn needs JavaScript; the sign-in and invite pages load the portal's own
  `/static/passkey.js` (no inline script; the CSP is unchanged), which runs the ceremony and posts
  the answer in a normal form.

**What the deployment needs**: an OpenID Connect client as for `oidc` (above); `AUTH_MODE=oidc`,
`LOCAL_ACCOUNTS=1`, `PUBLIC_URL` (its host is the passkeys' RP ID: moving the portal to another
address later invalidates them); the portal and policy folders ([Mounts](#mounts)) with `PORTAL_DB`
(in `view`) and `POLICY_FILE` (in every container); no new proxy route (every new path is `view`'s).

## Docker backend

Who does the servers' work, by `SERVER_BACKEND`:

- **`files`** (the default): the host's own jobs, through the [File contracts](#file-contracts)
  ([Host setup](#host-setup)). The portal never touches a server.
- **`docker`**: the portal's own engine, a seventh container (`MODE=engine`), makes and runs
  [itzg/minecraft-server](https://github.com/itzg/docker-minecraft-server) containers through the
  Docker Engine API.

**The interface both backends implement is the file contract.** The six modes are the same in both:
they write the lifecycle and control requests (`server-requests/`, `control/`) and read the status
(`servers-status`, `control-status`), whoever does the work. With `docker`, the engine is that
worker: it reads every request as untrusted, as the host's jobs do, does it through the Docker API,
and writes the status files. Inside the engine a small runtime interface (run, stop, remove, state)
does the container work. Only the engine talks to Docker; `view` and the writers, which people
reach, never get Docker access in either backend.

What the engine does:

- **Create** (`create`): the name rules and reserved names (`RESERVED_SERVERS` too), at most
  `MAX_SERVERS` servers, at most two deleted ones in their grace period (`limit_grace`), room on the
  disk (`CREATE_NEEDS_MB`), a tier of `DOCKER_TIERS`. It gives the server a new instance and a world
  folder, `DOCKER_DATA_DIR/worlds/<instance>/`, and makes its sign-up folders. There is no container
  until the first start.
- **Start, stop, restart** (the control requests): a start makes the container anew with the
  settings of that moment, so a tier change applies at the next start. The settings are the tier's
  memory, the title as MOTD, and the whitelist: the names approved on the server's Join page, plus
  `RESERVED` on main. One server runs at a time (`running`); a start that replaces another stops
  it first. The server stops itself after `SLEEP_MINUTES` without players (itzg's autostop); the
  page then shows it stopped, and anyone on its whitelist may start it again.
- **Delete**: the container is removed and the world kept for `GRACE_DAYS`. **Undelete** brings it
  back. After the grace period the world is removed for good. That purge is the engine's alone,
  and only ever of a `worlds/<32 hex>` folder it made.
- **Grant, revoke, transfer, tier, title**: in its registry (`DOCKER_DATA_DIR/registry.json`).
- **Status**: `servers-status` (with `limits`, `deleted`, `requests`, `running`) and
  `control-status` (each server's state from its container: `online`, `starting`, `stopped`,
  `failed`), every five seconds.

What it does not do (their pages stay empty or their requests are answered `not_allowed`):
modpacks, world imports, backups and restores, the players' and settings' controls, and an address
per server (the one that runs is on `DOCKER_PORT`). For those, use the `files` backend with the
host's own jobs.

**Its checks** (the engine trusts no request file):

- the request's form, replays (an id already answered, `created` older than a day or in the future),
  and the instance;
- the person, against `people.json`: without it the engine does nothing. A lifecycle action needs a
  maintainer; a title also a manager. A start needs a player or a maintainer; a stop, a restart or a
  replacement's stop needs the server's manager or a maintainer.
- at most ten requests of each kind a round, outcomes kept two days (at most 200: beyond them the
  oldest go with their request files, so no request is done twice);
- containers only its own: named `DOCKER_PREFIX<id>`, labelled `org.minecraft-portal.server=<id>`,
  checked before every stop or removal, and acted on by their id.

Each container runs as the engine's user (25565 by default), with every capability dropped,
`no-new-privileges`, a memory limit of the tier's heap plus a quarter (swap the same), at most 1024
processes and no restart policy. It mounts its world alone (`/data`) and is published on
`DOCKER_PORT`, on `DOCKER_NETWORK` (or `bridge`).

**Docker access, and the trade-off.** Give the engine a
[docker-socket-proxy](https://github.com/Tecnativa/docker-socket-proxy) on a network of its own:

- the engine reaches it by `DOCKER_URL`, `http://…`; a unix socket is refused;
- never mount the raw socket in the engine;
- never give the proxy to any other container.

The proxy allows the API sections it needs (`CONTAINERS`, `IMAGES` for the first pull, `POST`) and
nothing else. Even so, whoever may create containers through it can mount any host path. A proxy
cannot narrow that, so **the engine is as powerful as the Docker daemon it talks to**. The portal
keeps it to the one container that never serves a person's request, and checks every request file
before acting. Still, prefer a rootless Docker daemon, or a Docker host or VM of its own, for the
Minecraft containers. The `files` backend keeps all of this out of the portal; that is why it stays
the default.

| Variable               | Default                                  | What                                                                      |
|------------------------|------------------------------------------|---------------------------------------------------------------------------|
| `DOCKER_URL`           | (none)                                   | the docker-socket-proxy's `http(s)://host:port` (required)                |
| `DOCKER_HOST_DATA_DIR` | (none)                                   | `DOCKER_DATA_DIR` as the Docker host sees it, an absolute path (required) |
| `DOCKER_DATA_DIR`      | `/data/engine`                           | the engine's registry and the worlds (`worlds/<instance>/`)               |
| `DOCKER_IMAGE`         | `docker.io/itzg/minecraft-server:stable` | the servers' image (pin a tag or digest)                                  |
| `DOCKER_SERVER_TYPE`   | `VANILLA`                                | itzg's `TYPE` (`PAPER`, `FABRIC`, …)                                      |
| `DOCKER_TIERS`         | `small=2048,medium=4096`                 | the memory tiers, `name=MB` (the JVM's heap)                              |
| `DOCKER_PREFIX`        | `mc-`                                    | the containers' names' prefix                                             |
| `DOCKER_PORT`          | `25565`                                  | the host port the running server is published on                          |
| `DOCKER_NETWORK`       | (none: `bridge`)                         | the servers' network                                                      |
| `MAX_SERVERS`          | `4`                                      | servers at most                                                           |
| `GRACE_DAYS`           | `14`                                     | how long a deleted server's world is kept                                 |
| `SLEEP_MINUTES`        | `15`                                     | a server without players stops after this long                            |
| `CREATE_NEEDS_MB`      | `2048`                                   | the free space a creation needs on `DOCKER_DATA_DIR`'s disk               |

These are the engine's settings alone; the other modes read none of them (`SERVER_BACKEND` is
accepted everywhere, so it can stay in the shared environment). The engine's mounts:

- **rw**: `DOCKER_DATA_DIR`; `servers-status` and `control-status` (it writes them);
  `server-requests` and `control` (it removes answered requests' files a day later); the sign-ups'
  `requests` and `decisions` parents (it makes a new server's folders and reads the approved names).
- **ro**: `people`.

A Compose sketch beside the six containers of [Deployment](#deployment) (the writers and `view`
unchanged, `SERVER_BACKEND: docker` in the shared environment):

```yaml
  portal-engine:
    <<: *portal
    environment:
      <<: *env
      MODE: engine
      SERVER_BACKEND: docker
      DOCKER_URL: http://docker-proxy:2375
      DOCKER_HOST_DATA_DIR: /srv/minecraft/data/engine
      DOCKER_IMAGE: docker.io/itzg/minecraft-server:stable
      DOCKER_TIERS: small=2048,medium=4096,large=6144
    volumes:
      - *people
      - /srv/minecraft/data/engine:/data/engine
      - /srv/minecraft/data/servers-status:/data/servers-status
      - /srv/minecraft/data/control-status:/data/control-status
      - /srv/minecraft/data/server-requests:/data/server-requests
      - /srv/minecraft/data/control:/data/control
      - /srv/minecraft/data/signup:/data/requests
      - /srv/minecraft/data/signup-decisions:/data/decisions
    networks: [minecraft-engine]
  docker-proxy:
    image: ghcr.io/tecnativa/docker-socket-proxy:latest   # pin a version
    environment: {CONTAINERS: 1, IMAGES: 1, POST: 1}
    volumes: [/var/run/docker.sock:/var/run/docker.sock:ro]   # or a rootless daemon's socket
    networks: [minecraft-engine]
networks:
  minecraft-engine: {name: minecraft-engine, internal: true}
```

Every folder the engine writes belongs to its user (25565). The Minecraft containers need the way
out that Minecraft needs (Mojang's sessions, the image's downloads), and the published port.

## File contracts

The host's two files the portal reads first, both versioned: `"v": 1` is the version this release
reads; another one is answered 503 "update pending" (the deployment pins the release that matches).
Fields may be added within a version.

**`servers-status/status.json`** (the servers job's, read only, at most 1 MB): the servers,
read on every request. The portal reads these fields and ignores the others (`aliases`,
`created`, `disk_bytes`, … are the host's, for later releases):

```json
{"v": 1, "updated": "2026-12-24T10:16:02Z",
 "limits": {"max_existing": 4, "existing": 2, "grace_days": 14,
            "tiers": {"small": {"memory": "4g", "heap": "3072M"}, "medium": {},
                      "large": {"enabled": false}},
            "free_bytes": 21000000000, "create_needs_bytes": 24000000000},
 "running": {"server": "main", "instance": "<32 hex>", "players": 2, "empty_since": "<time>|null"},
 "servers": {"main": {"instance": "<32 hex>", "title": "Minecraft",
                      "address": "main.minecraft.example.org", "kind": "role|panel",
                      "state": "creating|active|deleting|failed",
                      "tier": "medium", "owner": "<person>", "managers": ["<person>"],
                      "stale_grants": ["<person>"],
                      "mods": {"loader": "fabric", "minecraft": "1.21.4", "kinds": ["mod", "datapack"]},
                      "wake_on_join": true, "tier_change": true}},
 "deleted": {"<32 hex instance>": {"server": "old", "deleted": "<time>", "purge_after": "<time>"}},
 "requests": {"<request id>": {"action": "create", "server": "creative", "by": "<person>",
                               "state": "queued|running|done|failed", "message": "<key>",
                               "updated": "<time>"}}},
 "vanilla": {"versions": ["1.21.11", "26.1"], "default": "26.1"}, "wake_on_join": true,
 "modpack_fetch": true, "icon": true, "crash_mails": true, "duplicate": true, "resource_packs": true}
```

**Optional, kinds of content:** a server's `mods.kinds` names what the host applies from its
list: `mod`, `datapack`, and on a server whose `loader` is `paper` or `purpur`, `plugin` (never
mods there, never plugins elsewhere; a `kinds` naming none of those leaves the server without a
mods page). Without the key the list takes mods (plugins on Paper or Purpur), and the mods page
offers no other kind; an entry of a kind the host no longer names can only be removed.

**Optional, modpacks from Modrinth:** `modpack_fetch` `true` says the host fetches a modpack the
maintainers chose from Modrinth's catalogue (`packs/<id>/FETCH.json`, below). Without it the pack
page shows no catalogue.

**Optional, resource packs from Modrinth:** `resource_packs` `true` says the host verifies and
applies a server's resource pack chosen from Modrinth (`mods/<id>/resourcepack.json`, below; it
needs `MODS_DIR`). Without it the resource pack page offers the address fields alone.

**Optional, the extras:** `icon` `true` says the host copies a server's icon
(`packs/<id>/ICON.png`, below) into the server as `server-icon.png` at its start (the options page
offers the upload only then); `crash_mails` `true` that its monitor mails a server's crash to those
who asked on their profile (`profiles/notifications.json`, below; the profile offers it only then);
`duplicate` `true` that it takes the lifecycle action `duplicate` (the access page offers it only
then). Each one's details are the host's contract; without them the pages offer none of them.

**Optional, wake on join:** `wake_on_join` `true` (at the top for every server, or in a server's
entry) says the host starts a sleeping or stopped server when a player on its whitelist joins it
in Minecraft; the server page then says so while it sleeps. Without it the page says nothing.

**Optional, vanilla's versions:** `vanilla.versions` (oldest first, each `[0-9A-Za-z._+-]{1,32}`,
at most 50, the rest left out) are the Minecraft versions the host can run vanilla on, `default`
the one an empty choice means (one of them, else the newest). The pack page's "Run without a
modpack" and `/new` offer them as a picker, newest first, the default selected; a version older
than the world's (`control-status`' `world_version`) is greyed out and explained. Without the key
both offer "the newest the server supports" alone (`"version": ""`), and a version is refused
(`version_not_offered`) unless the host lists it.

**Optional, Paper and Purpur:** `paper` and `purpur`, each as `vanilla` (`{"versions", "default"}`),
the versions the host can run that software on (a Java image and Velocity's modern forwarding for
each). Without a key that software is not offered. The pickers group the versions by software
(`<software>:<version>`; `vanilla:`, the newest, only while the host lists no vanilla versions);
the pack page selects the default of the software the server runs.

**Optional, for self-service (0.7.0):** `limits`, `running.players`,
`running.empty_since`, `deleted` and `requests`. Without them every page still works: the limits
are four servers, the tiers `small` and `medium`, no disk figures (`limits.existing` missing:
the servers `creating` or `active` are counted); nobody but the running server's managers and
the maintainers may stop it for another (its player count then from the control status); no
deleted server and no request state is shown. `limits.tiers` lists the tiers a server may take
(those without `"enabled": false`); a tier's `memory` (else its `heap`), Docker's way (`4g`,
`3072M`), makes its choice say its memory and, as a rough guide, what that suits (vanilla with
a few players, a light modpack, most modpacks, large ones); without both the tier's name alone. A
create is refused (and `/new` closed) while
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
`tier_change` (optional) says where the host takes a tier request: `true` the portal offers the
tier there (to whoever may change it, also on a `role` server, as the host's own one after its
hand-over), `false` it does not and refuses one before writing (`host_managed`); without it (or
another value) the tier goes with `kind`, as above. The host checks every tier request itself; a
tier it refuses (`not_allowed`) is shown with why the memory of that server is not changed here.
`mods` (optional) is the server's mod target: `loader` one of `fabric`, `forge`, `neoforge`,
`quilt`, `minecraft` its Minecraft version (`[0-9A-Za-z._+-]{1,32}`); with it (and `MODS_DIR`) the
server has a mods page ([Mods](#mods)), without it or for one not as it should be none.
`running` names the server that runs (or
is `null`). `main` is listed first, the others in the file's order. `updated` older than five
minutes (the host's job may be stuck) makes the portal read-only; while the file is missing, the
portal shows the servers of `SERVERS` read-only (the window before the host's first status).

**`people/people.json`** (the host's, read only, at most 1 MB; optional: while it is missing the
proxy's groups alone decide):

```json
{"v": 1, "people": {"<person>": {"groups": ["family", "maintainers"], "minecraft": ["<Minecraft name>"]}}}
```

`groups` decide, with the proxy's headers, whether a server's `owner` still owns it (in one of
`ADMIN_GROUPS`) and a manager still manages it (in one of `PLAYER_GROUPS`); a person missing from
the file holds no grant. `minecraft` (optional, at most 20) are the person's Minecraft names: one
approved on a server's whitelist (or, on main, one of `RESERVED`) lets them start it. Where it
names any for a person, their profile's names do not count (the host's file wins).

**Progress (optional, every status file below that has a place for it):** the one interface for
any host job's progress. While an operation runs, the host may add to its entry

```json
"progress": {"stage": "<key>", "percent": 42, "started_at": "2026-12-26T10:00:00Z", "message": "<key>",
             "step": 3, "steps": 6, "done": 12, "total": 40, "unit": "mods", "eta": 130,
             "updated": "2026-12-26T10:01:30Z", "step_max": 900, "ends_at": "2026-12-26T10:02:00Z"}
```

`stage` a key (`[a-z][a-z_]{0,31}`; without one there is no progress); the pages have texts for
`check`, `unpack`, `backup`, `place`, `start` (an import), `stopping`, `pack`, `install`, `mods`,
`container`, `loading`, `spawn` (a start, a wake-up, a modpack switch), `prepare`, `files`,
`network`, `panel`, `proxy`, `jobs`, `drain`, `move`, `remove` (a creation, undeletion or
deletion), and a generic one for another key. Every other field is optional, and one that is not
as described is ignored alone:

| Field        | What                                                                                     | Shown as                       |
|--------------|------------------------------------------------------------------------------------------|--------------------------------|
| `percent`    | how far the operation (or its step) is, 0 to 100; `null`: not known                      | the bar (moving while unknown) |
| `started_at` | when the operation began (UTC, `YYYY-MM-DDTHH:MM:SSZ`)                                   | "for 3 min"                    |
| `message`    | a detail: `downloading`, `waiting_lock`, `slow`                                          | its fixed text                 |
| `step`       | the step under way, 1 to `steps` (only with `steps`)                                     | "Step 3 of 6: …"               |
| `steps`      | how many steps the operation has, 1 to 100                                               | (with `step`)                  |
| `done`       | the step's units done, 0 to `total` (only with `total`)                                  | "12 of 40 mods."               |
| `total`      | the step's units in all, 1 to 10 000 000; without `percent`, `done` of it is the percent | (with `done`)                  |
| `unit`       | what `done` and `total` count: `files`, `mods`, `mb`, `chunks` (another: no units shown) | (with `done`)                  |
| `eta`        | the host's estimate of the seconds left, 0 to 86 400 (from its earlier runs)             | "About 2 min left."            |
| `updated`    | when the host last wrote it (at least every minute while it works)                       | no news since, below           |
| `step_max`   | the step's longest expected seconds, 1 to 86 400; default 600                            | (with `updated`)               |
| `ends_at`    | when the step ends by itself (UTC): the players' countdown before a stop or restart      | "25 s left.", counted down     |

**No news.** When `updated` is older than `step_max` (else ten minutes), the pages say "No news
from the server since …", with what to do, instead of the time left, and the bar stops
moving: a job that died never leaves an endless spinner.

It counts only on an import or lifecycle request `running`, and on a server `starting` or `busy`:
the host drops it when the operation ends. Places: `servers-status`'s `requests.<id>.progress`,
`import-status`'s `imports.<id>.progress`, `control-status`'s `servers.<id>.server.progress` (a
start, a wake-up, a restart, a modpack switch, a backup, a restore). A host that writes fewer
fields, or none, shows less: the pages never wait for one.

**How it ended (optional, `control-status`'s `servers.<id>.server.result`):** the host keeps the
outcome of a server's last job beside its state, replacing it with the next job's:

```json
"result": {"kind": "pack", "state": "failed", "stage": "install", "reason": "download_failed",
           "rolled_back_to": "Family 1.0.mrpack", "finished_at": "2026-12-26T10:04:00Z"}
```

`kind` one of `pack` (a modpack switch), `start`, `restart`, `backup`, `restore`, `mods`, `import`,
`crash` (the server stopped by itself while it ran);
`state` `done` or `failed`; `finished_at` required (the time it ended); optional `stage` (the stage
key it failed in), `reason` (`version_mismatch`, `loader_mismatch`, `download_failed`, `unhealthy`,
`backup_failed`, `copy_failed`, `no_space`, `stop_failed`, `timeout`, `error`; another key reads as
`error`), `detail` (a finer cause: `oom`, `java_version`, `missing_dependency`, `incompatible_mod`,
`downgrade`, `bad_choice`, `unsupported_version`, `port_in_use`, `world_corrupt`, `mod_crash`,
`watchdog`; another key adds nothing), `mod` (the mod it names, `[a-z0-9_.-]{1,64}`, with
`missing_dependency`, `incompatible_mod` or `mod_crash`) and `rolled_back_to` (the pack the server
went back to, an upload's name). A `failed` one is shown for a day after it ended, to everyone who
sees the server, as an alert on the server page (and, a modpack switch's, on the modpack page) and
in the top bar's list, with a Dismiss button (the script; remembered by the browser): what failed
and at which step, why in plain words, the pack it went back to, and what to do (a detail's own
advice: a bigger memory tier, the mod to add or remove; else the reason's). For those who may read
the server's log (`server.log`), the alert on the page also holds the host's lines around the
failure ([Logs](#logs)). The pack job's `applied/<id>/.failed` marker (below) is shown the same
way, as long as the host keeps it, also from a host that writes no `result`.

### Files

**`server-files/<id>/`** (optional, `SERVER_FILES_DIR`, the host's, read only by `view` and
`control`): the host's copy of a server's allowlisted folders, `config/` and `world/datapacks/`,
for the files page (`/s/<id>/files`, **`server.files`**: the server's owner and the admins). The
portal never opens the server's own data; the host copies a few times a minute what may be shown:

```json
{"v": 1, "instance": "<32 hex>", "updated": "<time>",
 "files": [{"path": "config/lithium.properties", "size": 38, "sha256": "<64 hex>", "text": true}]}
```

`index.json` lists at most 2000 files; each `path` is under one of the folders, of parts
`[A-Za-z0-9_+-][A-Za-z0-9 ._+-]*` (no hidden part, no `..`), at most 8 deep and 200 long, never
under a `mods` folder, never code (`.jar`, `.class`, …) nor a name that may hold a secret
(`secret`, `token`, `passw`, `credential`, `FabricProxy`, `forwarding`, `.key`, `.pem`, …); the
portal leaves out every other entry. A `text` file of at most 64 KB is copied to `tree/<path>`
(regular files and folders, no links); the page shows it only when it is UTF-8 without NUL and its
SHA-256 is the index's (else "changed since it was listed"), reading it part by part without
following a link.

The page shows the files as a tree: a folder each (a folder holding nothing but one folder shown
with it, `world/datapacks/`), its folders before its files, each by name, and how many files it
holds at any depth; the top folders open, the others closed. With the script the tab keeps the
folders as the person opened or closed them (`sessionStorage`, per server), also when the page
loads itself again, and offers "Open all folders" and "Close all folders". At most 2000 files: a
closed folder's rows are in the page but not laid out.

**An edit** (`POST /server/files`: `file`, `base` the SHA-256 shown, `content`): `control` checks
the file is a text file of the index, `base` still its SHA-256 (`file_changed` otherwise), the text
at most 64 KB of UTF-8 without NUL (line ends as `\n`) and changed; writes the text as
`edit-<16 hex>.txt` (0640) in the control folder and then the request
`{"action": "file_write", "path", "base", "content_file": "edit-<16 hex>.txt", "by"}` (removing the
text again when the request is refused). **The host** checks it all again (the person's
`server.files` from its own files, the path under the folders through `openat` without following a
link, `base` against the file as it is now, the text), keeps the version before, writes the new one
in place (a temporary file renamed), removes the text file, and answers as for every request; the
change counts at the server's next start.

![The files page: config/ open with its subfolders closed, each with its count, then its text files
with their sizes at the right; world/datapacks/ open below](docs/screenshots/files.png)

![The files page on a phone](docs/screenshots/files-phone.png)

![A text file in the editor, with "Save the change"](docs/screenshots/file-edit.png)

### Logs

**`server-logs/<id>/latest.json`** (optional, `SERVER_LOGS_DIR`, the host's, read only by `view`,
at most 512 KB): the tail of the server's output, **redacted by the host**, rewritten every few
seconds while it runs and kept from its last run while it does not:

```json
{"v": 1, "instance": "<32 hex>", "updated": "2026-12-28T10:00:05Z", "running": true,
 "started": "2026-12-28T09:12:00Z", "lines": ["[10:00:01] [Server thread/INFO]: Done (12.3s)!"]}
```

`instance` the server's (another one's file is not shown), `updated` when written, `running`
whether the server ran then, `started` (optional) since when; at most 500 `lines`, oldest first, of
at most 500 characters. The log page (`/s/<id>/log`, "Log" in the server's menu, for `server.log`)
shows them numbered with errors and warnings marked, the newest at the bottom; the script asks
`/s/<id>/log/part` again every 5 s while the server runs (every 30 s while it does not) and keeps
the list at its end unless the reader scrolled up. "Errors and warnings" (`?only=problems`) shows
those alone, their numbers kept; `/s/<id>/log.txt` downloads every line as text.

**`server-logs/<id>/live-<instance>.log`** (optional, the host's, read only by `view` and `live`):
the same redacted lines **appended as the server prints them** (within a second), one per line,
`\n` at each end, never rewritten; at 1 MiB, and at each new run of the server, the host renames it
to `live-<instance>.log.1` (between two lines; one kept) and begins a new one. When it is there the
log page's lines come from its end (its last 500, read from its last 256 KB; `latest.json` still
gives `running`, `started` and `updated`), and the [live updates](#live-updates) stream its new
lines; a last line without its `\n` waits until it is whole.

![The log page of a running server: twenty numbered lines of its output, a mod's warning and the
server's "Can't keep up" warning marked, a chunk save error with its stack trace marked as errors,
a player's address hidden](docs/screenshots/log.png)

Every page has one content width (`--content-max` in `portal.css`), so switching a server's
tabs never moves the layout; long rows, the log and the files wrap or scroll inside their own box,
and a form's fields keep a readable width at the same left edge. On a
computer a server's pages have their row of their own in the top bar, so what is under way keeps
one place beside the person on every page. Each page's heading is in its first card, the console's
prompt is framed as its field, and a phone's big button keeps its label on one line:

![The log page on a wide screen: the top bar with the person and "2 under way" on the first row,
the server's pages below; the log card headed Log, its lines across the wider page, the console's
prompt as high as its field](docs/screenshots/log-wide.png)

![The backups page on a phone: "Back up now" and "Back up and download" each on one
line](docs/screenshots/backups-phone.png)

![The options page's formatting codes in the dark theme: black, dark blue, dark red, dark purple
and dark grey each on a light chip](docs/screenshots/motd-legend-dark.png)

**Sharing the log** (optional, `MCLOGS_API`, for **`server.log.share`**: the server's managers,
owners and the admins; not its moderators): a card on the log page (the whole log's view, not
"Errors and warnings") sends every line of the log as it is then (the host's redacted tail, redacted
again) to mclo.gs (`POST <MCLOGS_API>/1/log`, JSON `content` and `source` `minecraft-portal`, each
read and write within 10 s, no redirect followed, at most two at once) once the person ticked that
it becomes readable by anyone with the link; at most 5 an hour each, and only while the portal may
write. The answer must name an id and the service's own address for it (`https://mclo.gs/<id>` for
`api.mclo.gs`), else nothing is shown. `view` keeps each person's shares of a server in memory for a
day: the log page lists their links to them alone, each with "Take it down" (`DELETE
<MCLOGS_API>/1/log/<id>` with the token mclo.gs answered with; also while read-only). A restart of
`view` forgets them (the logs then expire at mclo.gs). The deployment's egress must allow `view` to
reach the API's host on 443.

![The log page's Share the log card: what is sent where and what stays in it, the box to tick
that the log becomes readable by anyone with the link at mclo.gs, and Share the
log](docs/screenshots/log-share.png)

### Console

The **live console** is on the log page (so it needs `SERVER_LOGS_DIR`), for **`server.console`**
(the owner's decision): a server's **admins and owner** may send **any** command, also those the panel
has its own forms for; its **managers** the commands of `console_allowlist.txt` in the package,
beside `rbac_policy.csv` (`say`, `tell`, `msg`, `w`, `me`, `list`, `kick`, `tp`, `teleport`,
`gamemode`, `time`, `weather`, `difficulty`, `gamerule`, `give`, `effect`, `save-all`), a `give` of
a plain item alone (no components or NBT, no `[` or `{`; no command block, structure block, jigsaw,
barrier, debug stick or test block). A
host-managed server has no owner or manager in the portal: its admins alone. Players and viewers
never.

- **The command:** one line of at most 256 characters, no control characters (nor U+2028,
  U+2029), a leading `/` dropped; its first word (`minecraft:` dropped, `[a-z0-9_.-]{1,32}`) is its
  name, which decides for a manager. Refusals: `console_empty`, `console_long`, `console_bad`,
  `console_not_allowed`, `console_not_running` (the control status says the server neither runs
  nor starts), `console_rate`.
- **Rate:** at most 10 commands a minute and 100 an hour per person and server (counted from the
  control folder's requests), besides the ten unfinished requests of every request.
- **Audit:** each command is a control request (`action` `command`, `command`, `role`: the role the
  portal checked, `by`, `created`) and a line on the portal's standard error (`console: <person>
  (<role>) on <server>: sent: '<command>'`, or `refused <key>` for a refusal, also of a command
  never written); the host keeps its own journal line with the result.
- **The host** checks it all again (the role, the list for a manager), runs it through RCON as
  one argument (never a shell) and reports it in `control-status` like every request, with the
  command and its answer: `"command": "<as sent>"`, `"output": ["<line>"]` (at most 20 lines,
  redacted like the log), `message` `done`, `not_running`, `not_allowed`, `rate_limited`,
  `bad_request`, `timeout` or `error`. The page lists the last ten commands with their state and
  answer (masked once more), refreshed every 5 s (`/s/<id>/console`).
- **Layout:** the log page shows the log ("The server's output"), then the console, then "Share
  the log". The log and the console's answers keep one height and scroll inside (the log stays at
  its end unless its reader scrolled up; the answers where their reader left them), so what comes
  in never pushes the page down. A command's answer (sent, or why it was refused) shows in the
  console card, and the form's answer leads back there (`#h-console`).
- **State read back:** the panel shows what the server's files say (operators, bans, settings,
  running), so a change made in the console shows within a minute; the whitelist follows the
  approved sign-ups, so the console's hint says a name added there is dropped at the next whitelist
  run.

![The log page as a server's manager just after sending a command: the log's last lines in a box of
one height, then the console with "Sent to the server's console" in it, the commands a manager may
send, the hint that the panel reads the state back and the whitelist follows the
sign-ups, the command field, and the commands sent lately (time set day, list, say) with the
server's answers](docs/screenshots/console.png)

**`server-logs/<id>/failure.json`** (optional, `SERVER_LOGS_DIR`, the host's, read only by `view`,
at most 256 KB): the lines around a server's last failure, from its log or its crash report,
**redacted by the host** before the portal can read them:

```json
{"v": 1, "finished_at": "2026-12-26T10:04:00Z", "source": "log|crash_report",
 "lines": ["[10:04:00] [main/ERROR]: Mod create requires flywheel 1.0"]}
```

`finished_at` is the `result`'s (lines of another failure are not shown); at most 200 lines of
at most 500 characters (longer ones are cut), control characters dropped. They are shown, numbered
and with errors (`ERROR`, `FATAL`, exceptions, stack traces) and warnings marked, behind "The
server's log around it" in the failure's alert, to the admins, the server's owner and its managers
(`server.log`) alone: logs name players and may hold chat.

![A failed start on the server page as an admin: why (a mod dependency is missing, create) and
what to do, then the server's log around it, twelve numbered lines with the warning and the
errors marked and a player's address hidden](docs/screenshots/failure.png)

**Redaction.** The host masks before writing (its rule): IP addresses (v4 and v6), mail addresses,
values given by a name holding `password`, `secret`, `token`, `api_key`, `access_key`,
`authorization` or `credential` (`rcon.password=…`, `"access_token": "…"`), `Bearer` and `Basic`
credentials, and long runs of key-like characters (32 or more letters, digits, `+`, `=`, `_`, with
letters and digits both). The portal applies the same rules again to every line
as a second net (`logs.py`); player names, UUIDs, versions and Java class names stay.

### Usage

**`server-stats/<id>/stats.json`** (optional, `SERVER_STATS_DIR`, the host's, read only by `view`,
at most 64 KB): the host's samples of a server's usage while it runs, every `interval` seconds:

```json
{"v": 1, "instance": "<32 hex>", "updated": "2026-12-28T10:00:10Z", "interval": 10,
 "cpu_percent": 37.5, "cpu_cores": 2.0, "mem_bytes": 2147483648, "mem_limit": 4294967296,
 "tps": 19.9, "mspt": 12.4,
 "history": [{"at": "2026-12-28T09:45:20Z", "cpu_percent": 35.0, "mem_bytes": 2100000000, "tps": 20.0}]}
```

`cpu_percent` as `docker stats` gives it (100 is one core; 0 to 6400), `cpu_cores` the
container's limit (0.1 to 64; the page shows the share of it, else of one core), `mem_bytes` and
`mem_limit` in bytes, `tps` 0 to 20 and `mspt` (Minecraft's `tick query`, 1.20.3 and later), `history`
at most 90 samples, oldest first, each with its `at`. Every field is optional but `v`, `instance`
(the server's) and `updated`; one out of range is left out alone. The server page shows a usage
card (CPU, memory with a meter, ticks per second marked smooth, a little slow below 19.5 or laggy
below 15, each with a sparkline of the history) while the server runs, to those who hold
`server.stats` (players and above, not viewers); the script asks `/s/<id>/usage` for it again at
the host's `interval` (at least every 10 s) while the tab is shown. A sample older than three
intervals counts as none ("No numbers from the server yet").

![The server page of a running server with its usage card: CPU 42 % of 2 cores, memory 3.0 GiB of
4.0 GiB with a meter, 19.8 ticks per second marked smooth at 14.2 ms a tick, each with a sparkline
of the last fifteen minutes](docs/screenshots/usage.png)

**`profiles/profiles.json`** (optional, `PROFILES_DIR`; written by `view` alone under a lock, beside
it `.profiles.json.lock`, renamed into place, 0640, at most 1.5 MB; read by `view` and `control`): a
JSON list, one entry per person who saved names:

```json
[{"user": "<person>", "minecraft": ["<Minecraft name>"], "updated": "2026-12-26T10:00:00Z"}]
```

`user` a person's name (`[A-Za-z0-9._-]{1,64}`, once), `minecraft` at most five names of
`[A-Za-z0-9_]{3,16}`, none held by another entry or by another person in `people.json` (in any
case), `updated` a UTC time. Another entry makes the file unreadable (503). The host's jobs need not
read it: it lets nobody in.

**`profiles/notifications.json`** (optional, with `PROFILES_DIR` and `crash_mails`; written by
`view` alone as `profiles.json`, read by the host's monitor): who asked for crash mails, one entry
per person:

```json
[{"user": "<person>", "crash_mails": "owned|managed", "email": "<address>", "updated": "2026-12-28T10:00:00Z"}]
```

`owned`: the servers the person owns; `managed`: also those they manage. `email` is the address
their sign-in named when they chose (the proxy's mail header, a local account's verified address).
**The host checks who owns and manages each server itself** (its own files, never this list), and
mails nobody else.

![The profile's Crash mails card: crash mails of the servers milo owns go to milo@example.org, and
the choice never, a server I own crashes, a server I own or manage crashes](docs/screenshots/crash-mails.png)

A sign-in without a mail address gets the hint alone, no choices to save (unless it chose crash
mails before, which it can still stop):

![The profile's crash mails card without a mail address: the hint that the sign-in has
none, no form](docs/screenshots/crash-mails-no-address.png)

Every other file is one of a server's, in its folder of each per-function folder (`<id>/`); the
files are those of 0.4, and everything the portal
writes for a server names its instance (an added field the host's readers of 0.4 pass over).

**`mods/<id>/mods.json`** (optional, `MODS_DIR`; written by `control` alone under the folder's
lock, `flock` on `<id>/`, renamed into place, 0640, at most 256 KB; read by `view` and by the
host, which applies it at the server's next start):

```json
{"v": 1, "instance": "<32 hex>", "updated": "2026-12-26T10:00:00Z", "by": "<person>",
 "mods": [{"project": "AANobbMI", "slug": "sodium", "title": "Sodium", "version": "",
           "version_number": "", "loader": "fabric", "minecraft": "1.21.4",
           "client": "required|optional|unsupported|unknown",
           "added_by": "<person>", "added": "2026-12-26T10:00:00Z", "kind": "mod|datapack|plugin"}]}
```

At most 100 entries, each `project` once, in the order they were added. `project` is Modrinth's
project id (`[A-Za-z0-9]{8}`), `version` a version id (`[A-Za-z0-9]{8}`) or `""` for the newest
version that fits; `slug` (`[A-Za-z0-9._+-]{1,64}`), `title` and `version_number` (1 to 64 printable
characters) are for the pages alone; `loader` and `minecraft` the target the entry was chosen for (a
pin made for another target no longer counts; a data pack's `loader` is `datapack`); `client`
whether players need it; `kind` a mod (also when missing), a data pack or a plugin, one of the
server's `mods.kinds` when it was added. A file naming another `instance` (a server made again under
the name) is passed over; one that is not as it should be is answered 503. **The host** builds
itzg/minecraft-server's `MODRINTH_PROJECTS` from `project` and `version` alone (`<project>` or
`<project>:<version>`, comma-separated; each marked optional, `<project>?`, so a project without a
version that fits is skipped with a warning instead of stopping the start; a data pack as
`datapack:<project>?`, and an entry of a kind the server's `mods.kinds` does not name is skipped),
checks both patterns again, drops a pin whose `loader`/`minecraft` differ from the server's, never
uses `slug` or `title`, sets it even when the list is empty (so the image removes what it installed
before), and adds `MODRINTH_DOWNLOAD_DEPENDENCIES=required`; nothing a person typed reaches the
server's environment. It may report what it applied in `control-status`'s `server.mods` (below).

**`mods/<id>/resourcepack.json`** (optional, `MODS_DIR` and `servers-status`' `resource_packs`;
written by `control` alone under the mods folder's lock, renamed into place, 0640, at most 16 KB;
read by `view` and by the host, which applies it at the server's next start):

```json
{"v": 1, "instance": "<32 hex>", "updated": "2026-12-30T10:00:00Z", "by": "<person>",
 "pack": {"project": "50dA9Sha", "slug": "fresh-animations", "title": "Fresh Animations",
          "version": "Mhvuk1Hn", "version_number": "1.11.3", "minecraft": "1.21.11",
          "url": "https://cdn.modrinth.com/data/50dA9Sha/versions/Mhvuk1Hn/FreshAnimations_v1.11.3_1.20%2B.zip",
          "sha1": "<40 lower-case hex>", "size": 743111, "required": true, "prompt": "<0 to 160 characters>",
          "chosen_by": "<person>", "chosen": "<time>"}}
```

`"pack": null` after a removal. Each write's `updated` is later than the one before (a second on
when the clock has not moved on), so the host's report names the write it is about. `url` is the
version's primary file (else its only one) at
`https://cdn.modrinth.com/data/<project>/versions/<version>/`, a `.zip`; `sha1` and `size` as
Modrinth's API gives them (at most 262 144 000 bytes, Minecraft's limit); `required` whether
players must accept it; `prompt` the text of the question they see (printable, no `\`; `""`
Minecraft's own). `slug`, `title`, `version_number` are for the pages alone. A file naming another
`instance` is passed over; one that is not as it should be is answered 503. **The host** checks
every field again, `by`'s rights, asks Modrinth's API for the version again, downloads the file
once from the CDN to compare its SHA-1 (never keeping or serving it), and then sets
`resource-pack`, `resource-pack-sha1`, `resource-pack-id` (stable per project),
`require-resource-pack` and `resource-pack-prompt` (`{"text": …}`) at the server's next start; it
reports in `control-status`' `server.resource_pack` (below).

**`<id>/requests.json`** (written by `view` alone, mode 0640, beside it `.requests.json.lock`): a
JSON list, one object per request, appended:

```json
{"id": "<16 hex>", "name": "<Minecraft name>", "kind": "self|friend", "note": "<≤200 chars>",
 "requested_by": "<Remote-User>", "requested_by_email": "<Remote-Email>",
 "requested_by_email_verified": false, "created": "2026-12-14T10:00:00Z",
 "instance": "<the server's, 32 hex>"}
```

`requested_by_email` is the proxy's `Remote-Email` (or the OIDC sign-in's address) as it came, and
`requested_by_email_verified` `false`. For a local account (`requested_by` `local.<name>-<32 hex>`)
it is the account's mail address once verified by its link, with `requested_by_email_verified`
`true`, and `""` (`false`) while it has none or it is not verified yet, so the host mails a friend
whose request was approved without reading the portal's database. A request a manager lets in at
once has `""` (`false`). Requests written before this key have no `requested_by_email_verified` (and
`""` for a local account): the host reads it as `false`. The host checks the address again (one
`@`, no spaces or control characters, at most 254 characters) and uses it only for a local
account's request marked `true`.

The note is a friend's alone: the form shows it only while "For a friend" is chosen (CSS), and a
request for oneself is written with `"note": ""` whatever was sent.

The always-admitted names (`RESERVED`) are taken on main alone: on another
server they may be asked for.

**`<id>/decisions.json`** (written by `decide` alone): a JSON list of
`{"id", "name", "action": "approve|deny|remove", "by", "at", "instance"}`. A request's state is its
decisions applied in order: `pending`, then each decision its state allows (approve from
pending or denied, deny from pending, remove from approved) and that names the request's name.

Both are written under a lock, to a file beside them and renamed into place, at most 1.5 MB
(the whitelist job reads 2 MB). Every entry matches what the whitelist job accepts (a
name 3 to 16 of `A-Za-z0-9_`, a person's name 1 to 64 of `A-Za-z0-9._-`, …): a person whose
name does not is refused rather than written. Each mode reads the other's file as untrusted (no
link, regular, capped, every entry checked) and answers 503 when it is not as it should be.
Each mode locks only its own file (no folder is shared writable): a request and an approval of
an earlier denied request for the same name, at the same moment, can leave that name approved
once and pending once; the pending one cannot be approved then (the name is taken) and is denied.
`tests/golden/` holds the files of a scenario byte for byte, and `tests/whitelist_contract.py`
the host's own reading of them, copied from its whitelist job.

**`signup-status/<id>/status.json`** (the host's, read only):
`{"accounts": {"<name, lower case>": "<32 hex>"}}`.

**A server's packs folder** (`packs/<id>/`): `.mrpack` files and `CURRENT.txt`, which the pack job
writes (`The server runs <name>`, `The server runs vanilla <version>` for a server without a
modpack, or `The server has no modpack yet`); the server runs the newest valid pack by modification
time. `VANILLA.json` (optional, the host's to read): the maintainers' choice of vanilla; while it is
newer than the newest upload, the pack page marks no upload as next and says the server goes to
vanilla. With vanilla every upload may be deleted. The packs mode writes it (`POST /packs/software`,
`action` `choose`, `software` `vanilla`): `{"v": 1, "version": "<one of vanilla.versions>"}` or
`""` (the host's newest), 0640, written as a hidden `.incoming-<16 hex>.mrpack` and renamed over
an earlier choice, stamped newer than every upload; `action` `clear` removes it (a regular file
alone, never a link): the server goes back to the newest upload. **Paper and Purpur** are chosen
the same way as `SOFTWARE.json` (`{"v": 1, "software": "paper"|"purpur", "version": "<one of
paper.versions or purpur.versions>"}`, never `""`); the portal keeps at most one of the two choice
files (writing one removes the other; `clear` removes both), and the newest of the uploads and the
choice wins. `CURRENT.txt` then says `The server runs paper <version>` (or `purpur`). A choice is a
switch (a backup first, one way): the form takes the `choice` (`<software>:<version>`) and the
server's id typed as `confirm` (`switch_confirm_mismatch` otherwise); a version older than the
world's (`control-status`' `world_version`, when the packs mode has the control status mounted,
read only and optional) is refused (`version_downgrade`).

![The pack page as a maintainer: the running modpack, then "Run without a modpack" with the
world's version explained, a picker of software and Minecraft version (the host's versions of
Vanilla (Fabric), Paper and Purpur, newest first, those older than the world greyed out) with what
Vanilla (Fabric) is, and the server's name to type](docs/screenshots/pack-vanilla.png)

The pages name the software `vanilla` "Vanilla (Fabric)": Fabric with only the essentials, which
vanilla clients join and to which Fabric mods can be added (the Mods page). Only the label: the
contract's value stays `vanilla`.

**`ICON.png`** (optional, with `icon`; the packs mode writes it, the host reads it and keeps it):
the server's icon, from its options page (`POST /packs/icon`, **`server.settings`**: its managers,
owners and the admins). The upload must be a PNG of exactly 64 × 64 pixels (at most 256 KB, any
colour type and bit depth PNG allows, not interlaced, every chunk's CRC right, its image data
inflating to exactly the rows' size); the portal decodes it and writes the pixels anew as an 8-bit
RGBA PNG of `IHDR`, `IDAT` and `IEND` alone (no text, no profile, nothing riding along), 0640, as a
hidden `.incoming-<16 hex>.mrpack` renamed over the earlier icon. A plain form with `action`
`remove` removes it (a regular file alone). The host copies it into the server as
`server-icon.png` at its next start (and removes that file when `ICON.png` is gone), never through
a link; its pack job leaves `ICON.png` in the folder. `view` serves it to the server's people at
`/s/<id>/icon.png`.

![The options page's server icon card: a 64 by 64 grass block shown enlarged, the PNG file field
with "Exactly 64 × 64 pixels; it is drawn again here", Upload the icon and Remove the
icon](docs/screenshots/server-icon.png)

**`FETCH.json`** (optional, with `modpack_fetch`; the packs mode writes it, the host reads and
removes it): a modpack from Modrinth the maintainers chose on `/s/<id>/modpacks/<project>`, for the
host to download and place as an upload:

```json
{"v": 1, "instance": "<32 hex>", "by": "<person>", "at": "<time>", "project": "<8>", "version": "<8>",
 "title": "<≤64>", "version_number": "<≤64>", "size": 27137701, "sha512": "<128 hex>",
 "url": "https://cdn.modrinth.com/data/<project>/versions/<version>/<file>.mrpack",
 "name": "<an upload name>"}
```

`view` took the fields from Modrinth's API (a Fabric version's primary file at Modrinth's CDN, at
most `MAX_UPLOAD_MB`) and signed them as the mods' offers are; the packs mode writes only a signed
offer (0640, renamed into place over an unfinished one), never calls out, and refuses a `name` an
upload already has (`fetch_exists`). The host checks it all again, downloads the file from
`cdn.modrinth.com` alone, at most `size` bytes, checks the SHA-512, places it as `<name>` and treats
it as any upload; then it removes `FETCH.json` and writes `FETCH.result.json` (`{"v": 1, "at",
"result": "done|failed", "reason": "too_big|hash|download|name|exists", "name"}`), which the pack
page shows. An upload is written as
`.incoming-<16 hex>.mrpack` (hidden, so the pack job passes over it, and `.mrpack`, so its tidy-up
leaves it), checked whole, then linked to its name (never over another file, nor one differing only
in case) and so appears at once and complete.
A resumable upload's unfinished file is `.resume-<32 hex>-<size>.mrpack` (hidden and `.mrpack` for
the same reasons) until it is placed the same way; removed after a day without a chunk.
Leftovers of a broken-off upload are removed after a day. **`applied/<id>/.failed`** (optional): the
server's copy's name of the pack it did not become healthy with; shown as *failed* when readable.

**A server's imports folder** (`imports/<id>/`, written by `imports` alone, read by the host's
the import job, files 0640): per import, with `<id>` its UTC time and 8 random hex digits
(`20261224T101500Z-0123abcd`):

- `<id>.zip` or `<id>.tar.gz`: the archive as uploaded. Written as `.incoming-<16 hex>` (a
  resumable upload's as `.resume-<32 hex>-<size>`; hidden: the host passes over them), its first
  bytes checked to be a zip's (`PK\x03\x04`) or a gzip's (`\x1f\x8b\x08`) as its name says, then
  linked to its name (never over another file).
- `<id>.json`: the request, written once the archive is in place (the host takes an import only
  with both; a request that cannot be written takes its archive away):

  ```json
  {"id": "<id>", "server": "<server id>", "instance": "<32 hex>",
   "archive": "<id>.zip", "format": "zip|tar.gz", "name": "<the upload's name>",
   "size": 123, "parts": ["map", "players", "dimensions", "mods", "settings"], "player": "<name or empty>",
   "by": "<Remote-User>", "created": "2026-12-24T10:15:00Z"}
  ```

  `parts` always starts with `map`, then those chosen, in this order. `player` is the Minecraft name
  (`[A-Za-z0-9_]{3,16}`, or empty) a maintainer gives for a singleplayer world's or a Realm backup's
  own player (its data in `level.dat`): the host gives it that account. The upload's name matches
  `[A-Za-z0-9][A-Za-z0-9 ._+()-]{0,95}` and `.zip`, `.tar.gz` or `.tgz` (no `..`).
- `<id>.cancel` (empty): a maintainer cancelled the import while it waited (the status said
  `queued`, or nothing yet). The host looks for it under its lock right before it begins an
  import (and only then): it passes over a cancelled one and reports it `cancelled`; one it has
  begun goes on (the page says so: cancelled unless just begun).

At most three imports of a server may be unfinished (no state, `queued` or `running`) when another
is uploaded. Leftovers of a broken-off upload are removed after a day (incoming files, and an
archive whose request was never written); everything else in the folder is the host's to remove (it
keeps the last few). Each writer admits one upload at a time (a one-form upload, or a resumable
upload's start) and keeps the room every unfinished resumable upload of any of its servers still
needs; the chunks of resumable uploads arrive side by side. When `packs` and `imports` share a disk,
`MIN_FREE_MB` is the headroom between the two writers.

**`import-status/<id>/status.json`** (the host's, read only, at most 1 MB):
`{"imports": {"<id>": {"state": "queued|running|done|failed|cancelled", "message": "<key>",
"notes": ["<key>", …], "updated": "<time>"}}}`.
The page shows fixed texts for the keys it knows (`message`: `waiting`, `running`, `done`,
`cancelled`, `bad_request`, `bad_archive`, `unsafe_archive`, `too_large`, `no_world`,
`ambiguous_world`, `too_new`, `unknown_version`, `no_space`, `unhealthy`, `rollback_failed`,
`error`, `bedrock_world`; `notes`: `offline_players`, `no_players`, `no_dimensions`, `no_mods`,
`settings_applied`, `no_settings`, `gamerules_kept`, `gamerules_partial`, `not_started`,
`player_written`, `player_pending`, `player_unassigned`), a generic text for another; nothing the
archive holds is ever shown. An import without an entry is waiting.

**The control folder** (written by `control` alone, read by the host's control job,
files 0640): one request per action, `<id>.json` with `<id>` its UTC time and 8 random hex digits
(as an import's), written under a hidden name (`.incoming-<16 hex>.json`, which the host passes
over) and linked into place whole, never over another file:

```json
{"id": "<id>", "server": "main", "instance": "<32 hex>",
 "action": "start|stop|restart|backup|restore|op|deop|kick|ban|pardon|settings|command|ban_ip|pardon_ip|reset_player|keep_awake|new_world|reset_dimension|gamerules",
 "by": "<Remote-User>", "created": "2026-12-24T10:15:00Z",
 "player": "<Minecraft name, op|deop|kick|ban|pardon|ban_ip|reset_player>",
 "reason": "<≤ 100 characters, ban|ban_ip, optional>", "ip": "<a listed address, pardon_ip>",
 "backup": "<a name in the backups folder, restore>", "download": true,
 "label": "<a backup's name, optional>",
 "seed": "<≤ 32 of [A-Za-z0-9 _.,:+-], new_world>", "keep_seed": false,
 "level_type": "normal|flat|large_biomes|amplified", "structures": true, "dimension": "nether|end",
 "command": "<one line, command>", "role": "admin|owner|manager",
 "gamerules": {"<the server's name of a rule>": "true|false|<whole number>"},
 "settings": {"difficulty": "peaceful|easy|normal|hard", "gamemode": "survival|creative|adventure",
              "pvp": "true|false", "view_distance": "3…32", "simulation_distance": "3…32",
              "max_players": "1…100", "hardcore": "true|false", "force_gamemode": "true|false",
              "enable_command_block": "true|false", "allow_flight": "true|false",
              "spawn_protection": "0…64", "allow_nether": "true|false", "spawn_monsters": "true|false",
              "spawn_animals": "true|false", "spawn_npcs": "true|false", "motd": "<text>",
              "resource_pack": "https://…|", "resource_pack_sha1": "<40 hex>|",
              "require_resource_pack": "true|false"}}
```

`server` is the server the request is for, an `active` one of `servers-status`, and `instance` its
instance there (the form's, checked against the status: the host refuses another one,
`stale_instance`). `player` matches `[A-Za-z0-9_]{3,16}`; a ban's `reason` is one line of at most 100
characters without control characters, `"`, `\`, `$`, `` ` `` or `§`. `ban_ip` (a player online),
`pardon_ip` (an address the status lists in `ip_bans`) and `reset_player` (one player's data
deleted, the name typed again, while the server neither runs nor is being changed) are the
server's owner's and the admins' alone and carry their `role`; `backup`
`[A-Za-z0-9][A-Za-z0-9 ._+()-]{0,200}\.tar\.gz` (no `..`; a `-final` one only a maintainer's);
`settings` holds those a manager or maintainer changed (never one the status says the deployment
sets, nor one left as the page showed it, so a page shown before another maintainer's change does
not undo it), each one of its values; `enable_command_block` `true` only from an owner or admin.
The free texts may be `""` (none): `motd` at most 256 characters in two lines joined by the two
characters `\n`, each at most 59 characters besides its `§` codes (`§` followed by `0-9`, `a-f`,
`k-o` or `r` alone), without control characters, `"`, `\`, `$` or `` ` ``; `resource_pack` an
`https://` address of at most 512 printable ASCII characters without spaces, quotes, `$`, `<`,
`>` or `` ` ``, with a host name and no user part;
`resource_pack_sha1` 40 hexadecimal digits in lower case.

A start is written only while the status says the server neither runs nor is being changed
(`online`, `starting`, `busy`), the person may start it (a maintainer, its manager, or on its
whitelist), no start waits already for that server, and the
person asked fewer than `STARTS_PER_HOUR` times in the last hour (each server's starts apart)
(counted from the files: the host keeps finished requests' files a day). At most ten requests may be
unfinished (no state, `queued` or `running`). The checks and the write hold the folder's lock
(`flock` on the folder), so two requests at once cannot both pass them; a `Remote-User` that is no
person's name of `[A-Za-z0-9._-]{1,64}` is refused before (Security, Who). The host treats every
request as untrusted (its checks are its own) and does the work; nothing a person typed is sent
to the server's console but a checked Minecraft name, a console command ([Console](#console)) and
a game rule's checked value.
Leftovers of a broken-off write are removed
after a day.

A **keep-awake** (`{"action": "keep_awake", …}`) asks the host to postpone the server's sleep by
`AWAKE_MINUTES` (15; the host caps it at an hour from now and answers `awake_max` there). It is
written only for who may start the server, while a fresh status says it is `online` and names
`sleeps_at` (a host that reports it takes `keep_awake`), none of the person's is unfinished, and
they asked fewer than `KEEP_AWAKE_PER_HOUR` (4) times in the last hour (each server's apart, as
the starts).

A **world action** (`/server/world`, the import page's world card) is the server's owner's or an
admin's (`server.import`) and carries their `role`: `new_world` (`seed` empty for a random one, or
the world's own with `keep_seed` `true`; `level_type`; `structures`) or `reset_dimension`
(`dimension` `nether` or `end`), each only with the server's id typed again (`confirm`) and only
while the control status has the `world` part (the host's marker that it takes them). The host
stops the server, backs the world up first and starts it again; it checks the person itself.
`{"action": "backup", "download": true}` ("Back up and download") is a backup as any other; the
backups page then offers the person's newest backup of the last hour once the host lists the
request done (the archive its entry names in `backup`, else the newest manual backup made since
the request).

![The import page's world card: seed, type Normal, structures yes, dimensions Overworld, Nether
and End, with New world, Reset the Nether and Reset the End behind confirmations](docs/screenshots/world.png)

![The backups page: "Your copy of 2026-12-14 09:57 UTC is ready" with its download, and Back up
now beside Back up and download](docs/screenshots/backups-download.png)

A **game rules** request (`/server/settings?page=options` with `kind=gamerules`, the options page's
own form, `server.settings`) carries the rules changed (`rule_<name>` other than
`shown_rule_<name>`), by the names the server reported in `settings.gamerules`, each one of its
values: a switch `true|false` or a whole number in its range. The portal offers a fixed list of
common rules (`gamerules.GAMERULES`: keep inventory, the daylight and weather cycles, mob spawning
and griefing, fire spread, damage kinds, raids, patrols, traders, sleeping percentage, random tick
speed, spawn radius); a server that names them in snake_case (`keep_inventory`, from Minecraft
1.21.11) is matched by that spelling, and the rules 1.21.11 renamed (`advance_time`, `spawn_mobs`,
`raids`) by their new names. The host applies them with `gamerule <name> <value>` while
the server runs, else at its next start, and checks the person and the values itself.

A backup's optional **`label`** (the backups page's name field) is up to 40 characters of `A-Z a-z
0-9`, space, `.`, `+`, `(`, `)`, `-` (no `_`: the archive's name writes spaces so), without a space
at either end, `..` or a `.` at the end; the host names the archive `<time>-manual-<label, spaces as
_>.tar.gz` (a host that does not know `label` makes it unnamed).

![The backups page with a name field above Back up now and Back up and download, and the list:
a backup named "before the dragon fight", one made when the server went to sleep, one when it
stopped, and one by hand](docs/screenshots/backups-named.png)

A **start that replaces** another server adds
`"replace": {"server": "<id>", "instance": "<32 hex>"}` to `{"action": "start", …}`: the server
`servers-status` says runs (`running`), of its instance there. The portal writes it only when the
person may stop that server (its managers and the maintainers, by the headers and `people.json`;
anyone else once `running.players` is 0 and `running.empty_since` is at least
`REPLACE_EMPTY_MINUTES` old), and refuses a start while another server runs without it
(`other_running`) or when the rule does not allow it (`replace_refused`). The host checks it all
again under its own lock; without `running` in the status a start is written as before.

**The server-requests folder** (`server-requests/`, flat, written by `servers` alone, read by the
host's the servers job, files 0640): one request per lifecycle action, `<id>.json` with `<id>`
its UTC time and 8 random hex digits (`20261224T101500Z-0123abcd`, as a control request's),
written under a hidden name (`.incoming-<16 hex>.json`, which the host passes over) and linked
into place whole, never over another file; at most 4 KB:

```json
{"v": 1, "id": "<id>", "action": "<action>", "by": "<Remote-User>", "created": "2026-12-24T10:15:00Z",
 "server": "<server id>", "...": "the action's fields below"}
```

| `action`    | Fields besides `v`, `id`, `action`, `by`, `created`                           | Who (the portal's check)           |
|-------------|-------------------------------------------------------------------------------|------------------------------------|
| `create`    | `server`, `title`, `tier`, optional `pack_from` + `pack_from_instance` (both) | maintainers                        |
| `delete`    | `server`, `instance`, `confirm` (equal to `server`)                           | maintainers                        |
| `undelete`  | `server`, `instance` (the deleted one's)                                      | maintainers                        |
| `grant`     | `server`, `instance`, `person` (in `people.json`'s family, no manager yet)    | maintainers                        |
| `revoke`    | `server`, `instance`, `person` (one of its `managers` or `stale_grants`)      | maintainers                        |
| `transfer`  | `server`, `instance`, `person` (in `people.json`'s maintainers, not owner)    | maintainers                        |
| `tier`      | `server`, `instance`, `tier` (one of `limits.tiers`, not its own)             | maintainers                        |
| `title`     | `server`, `instance`, `title` (not its own)                                   | maintainers, the server's managers |
| `duplicate` | `server`, `instance`, `name` (a new server's), `title`                        | the server's owner, admins         |

No other field is ever written, every one a string. `by` is the person (`[A-Za-z0-9._-]{1,64}`);
`created` a UTC time; `create`'s optional `software` (`vanilla`, `paper`, `purpur`) comes with
`version`, one of that software's versions in `servers-status`, never beside `pack_from` (whose
modpack brings its version; without either the host starts the new server on its newest vanilla);
`instance` and `pack_from_instance` 32 hex digits, those `servers-status` lists for `server` and
`pack_from` (an `active` server; `delete` also a `failed` one; for `undelete` the instance under
`deleted`). A **new server's name** (`create`'s `server`) is `^[a-z][a-z0-9-]{1,18}[a-z0-9]$`
without `--` (3 to 20 characters, a DNS label), not one of the reserved names (`www`, `mail`, `api`,
`admin`, `portal`, `proxy`, `velocity`, `apps`, `minecraft`, `status`, `voice`, `map`, `files`,
`server`, `servers`, `new`, `create`, `deleted`, `static`, `s`, `try`, `default`, `config`, plus
`RESERVED_SERVERS`), nor a listed server's, a deleted one's in its grace period, or one a waiting
`create`, `undelete` or `duplicate` asks for (`duplicate`'s `name` follows the same rules). `title`
is 1 to 40 letters, digits, spaces and `.,!?'()+&:-` (Unicode letters and digits; no `$`, `%`, `§`,
`"`, backslash or control character), trimmed; `tier` `[a-z][a-z0-9-]{0,15}`; `person` a person's
name. A creation or undeletion is refused when the servers `creating` or `active` plus the waiting
creations and undeletions reach `limits.max_existing`, a creation also while the host says the disk
is too full (a duplicate too). There is no purge: a deleted server waits its grace period.

A **duplicate** (`POST /servers/duplicate`, the access page's card while `servers-status` says
`duplicate`; **`server.duplicate`**: the server's owner and the admins) asks the host for a new
server `name` titled `title`, with a copy of `server`'s world (all its dimensions, saved first),
modpack, extra mods and settings, on the source's tier, owned by `by`; its whitelist, operators and
bans start empty, and its access is the new owner's alone. The docker backend's engine answers
`not_allowed`.

![The access page's Duplicate the server card: what is copied and what starts empty, the new
server's name and title, and Duplicate](docs/screenshots/duplicate.png)

At the servers' limit (or with the disk too full) the card says why instead of offering a copy
that could only fail:

![The access page's Duplicate the server card at the limit: There are as many servers as there
may be: delete one first](docs/screenshots/duplicate-limit.png)

![The same card on a phone](docs/screenshots/duplicate-limit-phone.png)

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
            "software": "vanilla|modpack|<loader>", "loader": "fabric", "loader_version": "0.18.4",
            "world_version": "<level.dat's version name>", "sleep_minutes": 15, "updated": "<time>",
            "empty_since": "<time>", "sleeps_at": "<time>", "awake_until": "<time>",
            "mods": {"applied": "<the mods.json updated it started with>", "failed": ["<project id>"]},
            "resource_pack": {"updated": "<the resourcepack.json updated it is about>",
                              "state": "checking|ready|applied|refused", "reason": "<key>",
                              "checked": "<time>", "applied": "<time>"},
            "world": {"seed": "<64-bit integer>", "level_type": "normal|flat|large_biomes|amplified|single_biome|other",
                      "structures": true, "dimensions": ["overworld", "nether", "end"], "read": "<time>"}},
 "players": {"ops": ["<name>"], "inventory_ops": ["<name>"], "bans": ["<name>"],
             "ban_list": [{"name": "<name>", "created": "<time>", "source": "<who>", "reason": "<text>",
                           "expires": "forever|<time>"}],
             "ip_bans": [{"ip": "<address>", "created": "<time>", "source": "<who>", "reason": "<text>"}],
             "whitelist": ["<name>"], "lists_read": "<time>"},
 "settings": {"values": {"difficulty": "normal"}, "locked": ["max_players"], "restart_pending": false,
              "properties": {"difficulty": "normal", "spawn-protection": "16", "motd": "<text>"},
              "properties_read": "<time>", "gamerules": {"keepInventory": "false"},
              "gamerules_read": "<time>"},
 "requests": {"<id>": {"action": "<action>", "by": "<Remote-User>|join", "created": "<time>",
                       "via": "join", "player": "<name>",
                       "state": "queued|running|done|failed", "message": "<key>", "updated": "<time>"}}}}}
```

One entry per server id (each host job writes its own under the status file's lock); an entry
may name its `instance` (32 hex): one naming another instance than `servers-status`'s is shown
as not known. `/s/<id>/` shows the server's entry.

**What the server runs** (its Minecraft version and software, shown on the servers list, the
server page, the pack page and, the version alone, the front page) is taken from what the host
observes, each source filling only what the ones before left unknown: `software` (optional:
`vanilla`, `modpack`, or a loader's key `fabric`, `quilt`, `forge`, `neoforge`, `paper`,
`purpur`), `loader` (optional, a loader's key for a modpack), `loader_version` and `version`
(`[0-9A-Za-z._+-]{1,32}`); then `CURRENT.txt`'s vanilla line (passed over while `software` is
`modpack`); then the `dependencies` of the upload `CURRENT.txt` names (its `modrinth.index.json`:
`minecraft`, `fabric-loader`, `quilt-loader`, `forge`, `neoforge`); then `servers-status`'s `mods`.
A host that writes none of them shows the version alone, or nothing.

`world` (optional): the world as the host read it (`level.dat`, `server.properties`), shown on the
import page with "New world" and "Reset the Nether / the End"; without it neither form is shown. A
backup request's entry may name the archive it made (`backup`).

`gamerules` (optional): the game rules as the server has them (`gamerules_read` when the host
read them), by the server's own names; the options page shows those of the portal's list and
edits them; without it there is no editor (the console still changes rules).

![The options page's game rules: keep inventory, the day and night, weather, mobs, fire,
phantoms and health as switches, then the sleeping percentage, random tick speed and spawn radius
as numbers](docs/screenshots/gamerules.png)

`resource_pack` (optional): the host's word on `resourcepack.json` ([Resource pack](#resource-pack)):
`checking` (downloading it, or trying again), `ready` (verified: from the next start), `applied`
(the server started with it), `refused` with `reason` (`bad_request`, `not_allowed`, `not_cdn`,
`too_big`, `api`, `download`, `hash`, `locked`; another key reads as a generic refusal). One about
another `updated` than the file's, or none, reads "waiting for the host".

`world_version` (optional): the Minecraft version that last saved the world (`level.dat`'s
`Data.Version.Name`), shown on the server page; the pickers grey out every version the host's
downgrade check refuses (an older release; for a world of a snapshot, every other version).

`sleep_minutes` 0: the server never sleeps. Optional, while it runs: `empty_since` (when the last
player left), `sleeps_at` (when the host puts it to sleep if nobody joins, keep-awakes included) and
`awake_until` (until when a keep-awake holds it); the server page shows "goes to sleep at … (in N
min)" from `sleeps_at`, else from `empty_since` (else `running.empty_since`) plus `sleep_minutes`,
and offers "Keep it awake" only with `sleeps_at`. A start the host made for a player joining in
Minecraft has `by` `join`, `via` `join` and the `player`: the page says "Started by *player* joining
in Minecraft"; otherwise it names who started it. `mods` (optional): `applied` the `updated` of the
`mods.json` the server started with (the mods page says it waits for the next start while the list's
differs), `failed` the projects it could not install. `ops` are the portal's operators (a maintainer
may take them back), `inventory_ops` the deployment's (shown, not changed). Optional, the server's
own files as the host read them (`lists_read`): `ban_list` (`banned-players.json`, shown with when,
by whom and why in place of `bans`), `ip_bans` (`banned-ips.json`, shown to the server's owner and
the admins alone: personal data), `whitelist` (`whitelist.json`, on the join page for its managers).
`values` are the settings as they apply (the deployment's over the portal's over an imported
server's), `locked` those the deployment sets. `properties` (optional): the server's own
`server.properties` as the host last read it (`properties_read`), the settings' keys there
(`spawn-protection` for `spawn_protection`), values as strings (the MOTD as sent, `\n` between its
lines): the options page shows these as the current values and a value asked for that differs as
applying at the next start, and leaves out a setting the server's version lacks; without it, it
shows `values`. Every field is checked (names, versions, the known values); a status older than five
minutes is shown as old. The page shows fixed texts for the message keys it knows (`waiting`,
`running`, `done`, `next_start`, `already_running`, `not_running`, `rate_limited`, `no_pack`,
`start_failed`, `stop_failed`, `unknown_backup`, `bad_backup`, `too_new`, `no_space`, `unhealthy`,
`rollback_failed`, `locked`, `inventory_op`, `unknown_player`, `bad_request`, `error`, and for
several servers `other_running`, `replace_refused`, `waiting_slot`, `not_routed`, `stale_instance`,
`not_allowed`, `awake_max`), a generic text for another.

**A server's backups folder** (`world-backups/<id>/`, the host's, read only): the world backups,
`*.tar.gz` of the names above (hidden files, links and folders left out). The time is the one in the
name (`<YYYY-MM-DDTHHMMSSZ>-…`), else the file's; why it was made by its name: `-before-<pack>` (a
modpack switch), `-before-import-<id>`, `-before-restore`, `-manual`, `-manual-<name>` (a named
one: its name shown, `_` as spaces), `-replaced` (a restore by hand), `-final` (the last before the
server's deletion: listed, served and restored for the maintainers alone), `-stop` and `-sleep`
(the host's backups when the server stopped or went to sleep), else other.

## Security

- **Who**: every request's groups and role on the server are checked by the mode itself
  (`Remote-User` and `Remote-Groups`, or the headers configured in their place, and no other
  header: which only the proxy can set: each container is on a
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
  `people.json` in the mode itself (a maintainer must be one in both, while `people.json` is there,
  so an old session of a former maintainer changes nothing); every field is checked against an
  allowlist (the name rule and the reserved names, the title's characters, a tier the host offers, a
  person the page offers, the instances of `servers-status`) and the request is written whole with
  no other field; nothing typed is reflected (`?m=<key>`). The host checks it all again; a deletion
  needs the name typed and is undone for 14 days (no purge from the portal).
- **Servers**: a form names its server and instance; a writer takes it only for a server
  `servers-status` lists as `active`, of that instance, while the status is fresh and
  `READ_ONLY` is off. No path is made of what a person sent: a server's folders are built from
  a listed server's id (`[a-z0-9-]`), never made or replaced by the portal.
- **The person** (`Remote-User`): its copies (gunicorn joins a header sent more than once with
  commas), each without the whitespace around it, must all be alike, and the name, after
  `@<USER_DOMAIN>` is taken off, must be of `[A-Za-z0-9._-]{1,64}`. Anything else is refused in
  every mode (403, "Your account name cannot be used here") but the open paths (the front page,
  `/healthz`, the style, its font and the icon, which never read it), and described on stderr
  without the value (`refused: a Remote-User the portal cannot use: copies=… parts=… length=…
  classes=… comma=… space=… at=…`).
  `Remote-Name` (optional) is only shown: valid UTF-8, printable, at most 64 characters, else the
  name is shown.
- **Profiles** (`PROFILES_DIR`): a person changes only their own names (their token, their
  name from the headers), each `[A-Za-z0-9_]{3,16}`, at most five, none another person holds
  (their profile, `people.json`) nor one of `RESERVED`, under the file's lock; with `MOJANG_CHECK`
  each new one is looked up at Mojang's public profile API (`api.mojang.com`, no redirect followed,
  three seconds at most, two at once, ten new names a person an hour, the answer kept a day, a
  name not found ten minutes; no answer: nothing saved, the reason on stderr). The names are the
  person's own word: they never put a name on a whitelist, they count only where `people.json`
  names none for the person, and only for a sign-up the person made themselves (never another
  person's, never a `RESERVED` name or one `people.json` gives another person).
- **Roles** ([Roles and permissions](#roles-and-permissions)): every check is
  `allowed(person, permission, server)` over fixed roles and permissions (Casbin, the model and the
  permissions in the package); grants are given and taken back by `view` alone, which writes them
  to its SQLite database and the policy snapshot every other container reads (the snapshot holds
  Casbin's lines alone, each checked before Casbin reads it); admins come from `ADMIN_GROUPS` alone,
  host-managed servers take no owner or manager, a grant counts for one server instance.
- **Local accounts** ([Local accounts](#local-accounts)): passkeys checked whole by the portal
  (origin, RP ID, challenge once, user verification, signature, counter, user handle); passwords as
  argon2id hashes under a policy, locked per account and per client, with an optional TOTP code
  taken once; mailed links hashed, single use, 15 minutes, limited, never telling whether an address
  exists; invites stored hashed, single use, seven days; never an admin nor a global role; their
  sessions end everywhere when the account is disabled or a method revoked.
- **Forms**: a token per form, person and hour (HMAC-SHA256 with the secret file, valid for the hour
  it was made and the 11 after); a POST with `Sec-Fetch-Site` other than `same-origin`/`none`, or an
  `Origin` other than the `Host`, is refused; forms must be `application/x-www-form-urlencoded`
  (uploads `multipart/form-data`) with an exact `Content-Length` (no chunked bodies), at most 4 KB.
- **Uploads**: read as they arrive (never whole in memory), the token before the file, the
  file's name from an allowlist (`[A-Za-z0-9][A-Za-z0-9 ._+-]{0,95}.mrpack`, no `..`), the size
  capped while reading and before (`Content-Length`), the disk's free space kept; then checked
  whole: a zip with `modrinth.index.json` (at most 16 MB) for the game `minecraft`, and every
  path in the zip and the index relative and inside it (no `..`, `/`, `\`, drive).
- **Resumable uploads** ([Resumable uploads](#resumable-uploads)): the same checks as a
  one-form upload's at the start and at the end; every step's ticket signed by the writer and
  bound to the person, the server, its instance and the writer (a day at most); a chunk at most
  8 MiB, written only at the file's end and kept only with its SHA-256; a step's body refused by
  its length before it is read; at most three unfinished uploads per server and writer, their
  remaining room kept from the writer's other uploads, each removed after a day unused; the
  partial files hidden, named by a random id and the size alone, removed only under their lock.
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
- **Pages**: everything shown is escaped (Jinja's autoescape); a strict CSP (`default-src 'none'`,
  the style and its font the portal's own files (`style-src 'self'`, `font-src 'self'`), images from
  the portal, forms to the portal, no frames, scripts only the portal's own file
  (`script-src 'self'`, its requests to the portal alone, `connect-src 'self'`), nothing inline; the
  mods pages alone also show images from `https://cdn.modrinth.com`), `nosniff`, `no-referrer`,
  `no-store` (but the public front page, the style, the font and the icon, which hold nobody's
  data); `Cross-Origin-Resource-Policy: same-origin` on every answer but the icon's (`/icon`,
  `/favicon.ico`: `cross-origin`, so another site, such as a start page, may show it).
- **Files read** are capped (the request files 2 MB, the statuses 1 MB, an import's and a
  control request 4 KB, the icon 1 MB) and never
  followed through a link.
- **Process**: non-root (25565), read-only root, no capabilities needed, no access log (the
  people's names), no network egress (but the optional Mojang lookup).

## Deployment

The portal runs as six containers of one image, each with the mounts and the environment of its
mode ([Modes](#modes), [Mounts](#mounts)), on networks of their own that only the proxy also
joins. Build the image from a release tag `vX.Y.Z` (or use one your CI publishes):

```sh
git checkout vX.Y.Z && docker build -t minecraft-portal:X.Y.Z .
```

Make the form secret once, readable by the portal's user (25565), the same file for all six:

```sh
mkdir -p /srv/minecraft/config && head -c 48 /dev/urandom | base64 > /srv/minecraft/config/portal.secret
chown 25565:25565 /srv/minecraft/config/portal.secret && chmod 0400 /srv/minecraft/config/portal.secret
```

A Compose file, with `<data>` = `/srv/minecraft/data` and `<config>` = `/srv/minecraft/config`
(the [host setup](#host-setup) below makes the folders):

```yaml
x-portal: &portal
  image: minecraft-portal:X.Y.Z   # a release (Releases)
  user: "25565:25565"            # the owner of the folders the modes write
  read_only: true
  cap_drop: [ALL]
  security_opt: [no-new-privileges:true]
  mem_limit: 128m
  restart: unless-stopped
  environment: &env
    FAMILY_GROUP: family           # your proxy's group names (these are the defaults)
    MAINTAINER_GROUP: maintainers
    RESERVED: Steve,Alex           # Minecraft names always let in on main (optional)
    MAX_UPLOAD_MB: "256"
    MAX_IMPORT_MB: "4096"
    STARTS_PER_HOUR: "3"
    SIGN_OUT_URL: https://auth.example.org/logout?rd=https%3A%2F%2Fportal.example.org%2F
    READ_ONLY: "0"                 # "1" during maintenance
x-secret: &secret /srv/minecraft/config/portal.secret:/run/secrets/portal:ro
x-status: &status /srv/minecraft/data/servers-status:/data/servers-status:ro
x-people: &people /srv/minecraft/config/people:/data/people:ro
services:
  portal:
    <<: *portal
    environment: {<<: *env, MODE: view, APPLIED_DIR: /data/applied}
    volumes:
      - *secret
      - *status
      - *people
      - /srv/minecraft/data/signup:/data/requests
      - /srv/minecraft/data/signup-decisions:/data/decisions:ro
      - /srv/minecraft/data/signup-status:/data/status:ro
      - /srv/minecraft/data/packs:/data/packs:ro
      - /srv/minecraft/data/applied:/data/applied:ro
      - /srv/minecraft/data/imports:/data/imports:ro
      - /srv/minecraft/data/import-status:/data/import-status:ro
      - /srv/minecraft/data/control-status:/data/control-status:ro
      - /srv/minecraft/data/world-backups:/data/backups:ro
      - /srv/minecraft/config/branding:/branding:ro
    networks: [minecraft-portal]
  portal-decide:
    <<: *portal
    environment: {<<: *env, MODE: decide}
    volumes:
      - *secret
      - *status
      - *people
      - /srv/minecraft/data/signup:/data/requests:ro
      - /srv/minecraft/data/signup-decisions:/data/decisions
    networks: [minecraft-portal-decide]
  portal-packs:
    <<: *portal
    environment: {<<: *env, MODE: packs}
    volumes:
      - *secret
      - *status
      - /srv/minecraft/data/packs:/data/packs
    networks: [minecraft-portal-packs]
  portal-imports:
    <<: *portal
    environment: {<<: *env, MODE: imports}
    volumes:
      - *secret
      - *status
      - /srv/minecraft/data/imports:/data/imports
      - /srv/minecraft/data/import-status:/data/import-status:ro
    networks: [minecraft-portal-imports]
  portal-control:
    <<: *portal
    environment: {<<: *env, MODE: control}
    volumes:
      - *secret
      - *status
      - *people
      - /srv/minecraft/data/signup:/data/requests:ro
      - /srv/minecraft/data/signup-decisions:/data/decisions:ro
      - /srv/minecraft/data/control:/data/control
      - /srv/minecraft/data/control-status:/data/control-status:ro
    networks: [minecraft-portal-control]
  portal-servers:
    <<: *portal
    environment: {<<: *env, MODE: servers}
    volumes:
      - *secret
      - *status
      - *people
      - /srv/minecraft/data/server-requests:/data/server-requests
    networks: [minecraft-portal-servers]
  portal-live:   # optional: the live updates (with LIVE: "1" on portal; the proxy's /live route)
    <<: *portal
    environment:
      <<: *env
      MODE: live
      APPLIED_DIR: /data/applied
      SERVER_LOGS_DIR: /data/server-logs
      SERVER_STATS_DIR: /data/server-stats
    volumes:
      - *secret
      - *status
      - *people
      - /srv/minecraft/data/control-status:/data/control-status:ro
      - /srv/minecraft/data/server-logs:/data/server-logs:ro
      - /srv/minecraft/data/server-stats:/data/server-stats:ro
      - /srv/minecraft/data/import-status:/data/import-status:ro
      - /srv/minecraft/data/signup-status:/data/status:ro
      - /srv/minecraft/data/packs:/data/packs:ro
      - /srv/minecraft/data/world-backups:/data/backups:ro
      - /srv/minecraft/data/applied:/data/applied:ro
    networks: [minecraft-portal-live]
networks:      # each shared with the proxy alone, internal (no way out); fixed names
  minecraft-portal: {name: minecraft-portal, internal: true}
  minecraft-portal-decide: {name: minecraft-portal-decide, internal: true}
  minecraft-portal-packs: {name: minecraft-portal-packs, internal: true}
  minecraft-portal-imports: {name: minecraft-portal-imports, internal: true}
  minecraft-portal-control: {name: minecraft-portal-control, internal: true}
  minecraft-portal-servers: {name: minecraft-portal-servers, internal: true}
  minecraft-portal-live: {name: minecraft-portal-live, internal: true}
```

The proxy joins these six networks (in its own Compose project as `external` networks, by the
names above) and routes as in [Routes](#routes): the writers' paths to their containers, the
rest of the portal's host to `view`, every one of them through the forward authentication, which
passes `Remote-User`, `Remote-Groups`, `Remote-Email` and `Remote-Name` and drops the client's own
copies; optionally the public routes of the [front page](#public-front-page) and the
[modpack](#public-modpack). With Traefik (its dynamic configuration; the forward authentication
here Authelia's, at `http://authelia:9091`; any sign-in that answers Traefik's `forwardAuth`
with these headers will do):

```yaml
http:
  middlewares:
    minecraft-auth:
      forwardAuth:
        address: http://authelia:9091/api/authz/forward-auth
        # Copied from the sign-in's answer; the client's own copies are removed first.
        authResponseHeaders: [Remote-User, Remote-Groups, Remote-Email, Remote-Name]
  services:
    minecraft-portal: {loadBalancer: {servers: [{url: "http://portal:8080"}]}}
    minecraft-portal-decide: {loadBalancer: {servers: [{url: "http://portal-decide:8080"}]}}
    minecraft-portal-packs: {loadBalancer: {servers: [{url: "http://portal-packs:8080"}]}}
    minecraft-portal-imports: {loadBalancer: {servers: [{url: "http://portal-imports:8080"}]}}
    minecraft-portal-control: {loadBalancer: {servers: [{url: "http://portal-control:8080"}]}}
    minecraft-portal-servers: {loadBalancer: {servers: [{url: "http://portal-servers:8080"}]}}
    minecraft-portal-live: {loadBalancer: {servers: [{url: "http://portal-live:8080"}]}}
  routers:
    minecraft-view:
      entryPoints: [https]
      rule: Host(`portal.example.org`)
      middlewares: [minecraft-auth]
      service: minecraft-portal
      tls: {certresolver: letsencrypt}
    minecraft-decide:
      entryPoints: [https]
      rule: Host(`portal.example.org`) && Path(`/join/decide`)
      middlewares: [minecraft-auth]
      service: minecraft-portal-decide
      tls: {certresolver: letsencrypt}
    minecraft-packs:
      entryPoints: [https]
      rule: Host(`portal.example.org`) && (Path(`/packs/upload`) || Path(`/packs/delete`))
      middlewares: [minecraft-auth]
      service: minecraft-portal-packs
      tls: {certresolver: letsencrypt}
    minecraft-imports:
      entryPoints: [https]
      rule: Host(`portal.example.org`) && (Path(`/import/upload`) || Path(`/import/cancel`))
      middlewares: [minecraft-auth]
      service: minecraft-portal-imports
      tls: {certresolver: letsencrypt}
    minecraft-control:
      entryPoints: [https]
      rule: >-
        Host(`portal.example.org`) && (Path(`/server/start`) || Path(`/server/stop`)
        || Path(`/server/restart`) || Path(`/server/players`) || Path(`/server/settings`)
        || Path(`/backups/create`) || Path(`/backups/restore`) || Path(`/server/mods`)
        || Path(`/server/console`) || Path(`/server/world`))
      middlewares: [minecraft-auth]
      service: minecraft-portal-control
      tls: {certresolver: letsencrypt}
    minecraft-servers:
      entryPoints: [https]
      rule: >-
        Host(`portal.example.org`) && (Path(`/servers/create`) || Path(`/servers/delete`)
        || Path(`/servers/undelete`) || Path(`/servers/grant`) || Path(`/servers/revoke`)
        || Path(`/servers/transfer`) || Path(`/servers/tier`) || Path(`/servers/title`))
      middlewares: [minecraft-auth]
      service: minecraft-portal-servers
      tls: {certresolver: letsencrypt}
    minecraft-live:   # no compress or buffering middleware here: events must pass at once
      entryPoints: [https]
      rule: Host(`portal.example.org`) && PathPrefix(`/live`)
      middlewares: [minecraft-auth]
      service: minecraft-portal-live
      tls: {certresolver: letsencrypt}
```

The writers' rules are longer than `view`'s and so win by Traefik's default priority. With a
sign-in whose users are mail addresses, give every container `USER_DOMAIN`. The uploads' routes
need a body limit of at least `MAX_UPLOAD_MB` (packs) and `MAX_IMPORT_MB` (worlds) plus 64 KiB
(the form's other fields), or none, and a read timeout of at least `UPLOAD_SECONDS` and
`IMPORT_SECONDS` (Traefik's entry point `respondingTimeouts.readTimeout`). Settings that a page
shows and a writer checks (`MAX_UPLOAD_MB`, `MAX_IMPORT_MB`, `RESERVED`, `RESERVED_SERVERS`,
`REPLACE_EMPTY_MINUTES`, `STARTS_PER_HOUR`, the groups) belong in the shared environment, so that
`view` and the writers agree. An icon for the header and the tab goes into `<config>/branding/`
(`icon.png`, about 192 pixels, `icon.svg` or `favicon.ico`); without one the portal shows a
neutral one.

Every container checks its own health (`/healthz`, the image's `HEALTHCHECK`); a wrong setting
stops it at its start with the reason on stderr.

### Host setup

What the host provides, in the [File contracts](#file-contracts)' forms:

1. **The folders** of the table in [Mounts](#mounts). Every per-function folder (`signup`,
   `signup-decisions`, `signup-status`, `packs`, `applied`, `imports`, `import-status`,
   `world-backups`) root-owned, 0755, with a folder per server inside (`<folder>/<id>/`), made
   when the server is made. The `<id>` folders the portal writes (`signup/<id>`,
   `signup-decisions/<id>`, `packs/<id>`, `imports/<id>`) belong to 25565 (0750);
   `signup-status/<id>`, `import-status/<id>` and `applied/<id>` to root (0755, the files 0644);
   `world-backups/<id>` to root, group 25565, 2750 (each backup 0640). `control/`,
   `control-status/` and `server-requests/` are flat; `control/` and `server-requests/` belong to
   25565 (0750), `control-status/` to root (0755, `status.json` 0644).
2. **`<data>/servers-status/status.json`** (root, folder 0755, file 0644), written at least every
   minute (older than five minutes, the portal is read-only): at the least `v` (1), `updated`,
   `running` and `servers`, each server with its `instance`, `title`, `address`, `state`, `tier`,
   `owner`, `managers` and `stale_grants`.
3. **`<config>/people/people.json`** (root, folder 0755, file 0644), from the user directory of
   your sign-in: each person's `groups` (the same names as the proxy's) and, where known, their
   Minecraft names (`minecraft`). Replaced atomically (a new file renamed over it).
4. **The host's jobs**, each reading the portal's requests as untrusted and writing its status:
   the whitelist job (sign-ups, `signup-status`), the pack job (`CURRENT.txt`, `applied`), the
   import job (`import-status`), the control job (`control-status`, the world backups) and the
   servers job (`servers-status`, the lifecycle requests). Each takes a request's `instance` and
   refuses another one than its own (`stale_instance`).
5. **For self-service** (the `servers` mode): the servers job reads `server-requests/` as the
   table in File contracts says (the version, every field, the name rules, the reserved names,
   `by` against `people.json`, the instance, replays) and reports each request under `requests`,
   with `limits`, `deleted` and `running.players` / `running.empty_since`; the control job takes
   a start's `replace` and refuses it with `replace_refused` when its own rule disagrees. Without
   these the pages still work, but `/new` and `/s/<id>/access` write requests nobody takes, and
   without the `servers` container their forms reach no writer (the pages show them for the
   maintainers either way).

## Development

```sh
python3 -m venv .venv && .venv/bin/pip install --require-hashes --no-deps -r requirements.txt
.venv/bin/pip install --group dev
.venv/bin/black --check src tests && .venv/bin/pylint src tests && .venv/bin/pyright
.venv/bin/coverage run -m pytest && .venv/bin/coverage report
npx --yes markdownlint-cli2@0.25.0
docker build -t minecraft-portal .
make browser-test
```

The tests use Flask's test client, and start `python -m minecraft_portal` (gunicorn) on a free local
port for what only the server does. `requirements.txt` pins what the image installs (below). The
Markdown
follows `.markdownlint-cli2.yaml` (lines of at most 100 characters, tables exempt). CI
(`.forgejo/workflows/ci.yml`, Forgejo Actions) runs the same, builds the image, starts each mode
once, and pushes it to the Forgejo instance's container registry as `:main` and `:sha-<12>` from
main (`:<version>` and `:latest` from a tag `v<version>`), weekly too on a fresh base image.

`make browser-test` (Docker with Compose) runs the [live updates](#live-updates) in a real
browser: `tests/browser/compose.yml` builds the image and starts `view` with `LIVE=1` and the
`live` mode at one address behind a stand-in for the proxy (`serve.py`: the person from a cookie,
`/live` to `live`), on a volume of the host's folders (`files.py`), and drives headless Chromium
with Playwright (`check_live.py`, in Playwright's image, pinned by digest). The test changes the
files on disk while a page is open and checks that the usage card, a bar, the log's new lines and
a console refresh show within 2 s without a reload, and a state change by the page's reload; that
the polling still updates the page while `live` answers 503; that a stream that ends is opened
again with `Last-Event-ID` and a tab shown again with `?last=`, without a line lost or twice; that
a stream lost for good leaves the polling at its own pace; that more lines than the page keeps
load the log anew, also once a reader scrolled up in it is back at its end; and that one person's
stream gets nothing of another's server nor a stream they may not follow; and that the files
page's folders stay as the person opened or closed them (also by the keyboard, and all at once)
when the page loads again. Then `check_layout.py` checks, at a desktop's width and a phone's, that
the mods list's buttons keep to one right edge whatever each row's text; and on a phone that the
top bar keeps a server's pages behind its menu (opened by a tap and by the keyboard) and scrolls
away, and that no page, switcher or long badge is wider than the screen; and that those who
decide find the join page's request waiting before their own form (folded) and "Let a name
in", that a busy server's long lists are folded and open on asking, and that every setting is on
the options page with one save inside a card. CI runs it as the job `browser`, before the image.

### Dependencies

`requirements.in` names the packages the portal imports itself; `requirements.txt` is compiled from
it by [pip-tools](https://pip-tools.readthedocs.io/)' `pip-compile`, with every package the image
installs (theirs too) at an exact version and with its hashes. The image and CI install it with
`pip install --require-hashes --no-deps`, so nothing else gets in, and CI fails when
`requirements.txt` no longer matches `requirements.in`. To add, remove or update a dependency, edit
`requirements.in` (a bound such as `flask>=3.1` where one is needed) and compile again, with
Python 3.14 (the image's) and the pip-tools that CI pins (`.forgejo/workflows/ci.yml`):

```sh
python3.14 -m venv /tmp/pip-tools && /tmp/pip-tools/bin/pip install pip==26.3 pip-tools==7.7.0
/tmp/pip-tools/bin/pip-compile --generate-hashes --strip-extras --allow-unsafe \
  --output-file=requirements.txt requirements.in
```

pip-compile keeps the versions already in `requirements.txt`; `--upgrade-package <name>` raises
one (with what it needs), `--upgrade` all. Commit both files. Renovate does the same in its pull
requests (its `pip-compile` manager), so a dependency's dependencies move with it. The tools of the
dev group stay pinned in `pyproject.toml`.

## Releases

Commits follow [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`,
`docs:`, …). The release bot (a job on the Forgejo instance) runs weekly: when the commits since the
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
