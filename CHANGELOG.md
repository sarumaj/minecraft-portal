# Changelog

All notable changes to this project are documented in this file. The release bot
writes each version's section from the commits (Conventional Commits) and the hand-written
Unreleased section.

<!-- markdownlint-disable MD013 -->

## Unreleased

## 0.4.0 - 2026-12-24

### Added

- **control:** the server page (`/server`) for everyone signed in: the server's state
  (online, starting, sleeping, stopped, failed, being changed), who is online, its Minecraft
  version and modpack; the start of a sleeping or stopped server for the family and the
  maintainers (one waiting at a time, at most `STARTS_PER_HOUR` a person, default 3); for the
  maintainers the stop and the restart, the recent actions with the host's states, the players
  (operators, kick, ban, pardon, the ban list) and the settings (difficulty, default game mode,
  PvP, view and simulation distance, most players; those the inventory sets shown, not
  changed). The world backups page (`/backups`, maintainers): every backup with its time, why it
  was made and its size, its download, its restore, and a backup now. A fifth mode, `control`,
  writes the requests into `CONTROL_DIR` (one small file each) for the host's
  `minecraft-control`, whose status `view` reads from `CONTROL_STATUS_FILE`; `view` lists and
  serves the backups from `BACKUPS_DIR` (read-only). New mounts `/data/control` (`control` rw),
  `/data/control-status` (`view`, `control` ro) and `/data/backups` (`view` ro), and a proxy
  route for the control paths. Every request names its server (`server`, one of `SERVERS`,
  default `main`) and the status has an entry per server, for more servers later.

## 0.3.0 - 2026-12-24

### Added

- **import:** singleplayer worlds and Realms' backups: an optional Minecraft name on the import
  form (`player` in the request), whose account the host gives the world's own player
  (`level.dat`'s `Player`); Bedrock worlds are refused with their own message
  (`bedrock_world`, convert to Java first); the host's notes `player_written`,
  `player_pending`, `player_unassigned`.

## 0.2.0 - 2026-12-24

### Added

- **import:** the world import page (`/import`, maintainers) and a fourth mode, `imports`, for
  its writer: a world from another Java server as a `.zip` or `.tar.gz` archive (streamed,
  `MAX_IMPORT_MB`, default 4096, within `IMPORT_SECONDS`), with the parts to bring besides the
  map (players' data, Nether and End, mods' data, settings) as a request beside it in
  `IMPORTS_DIR`; the imports' states from the host's `IMPORT_STATUS_FILE`, and the cancellation
  of a waiting one. New mounts `/data/imports` (`imports` rw, `view` ro) and
  `/data/import-status` (ro); the proxy routes `/import/upload` and `/import/cancel` to `imports`.

## 0.1.1 - 2026-12-24

### Fixed

- **ci:** run the tests as the test user with setpriv, not su

## 0.1.0 - 2026-12-24

The first release: the web portal of the family's Minecraft server, in place of the HomeLab
`minecraft` role's File Browser pack page and its two sign-up containers.

### Added

- **The modpack page** (`/`): the Modrinth modpack (`.mrpack`) the server runs and every
  uploaded pack with its size and date, as downloads for the family; for the maintainers the
  upload of a new pack (checked whole as a Modrinth pack before it appears) and the deletion of
  an old one, never of the one the server runs.
- **The sign-up page** (`/join`): a family member asks for a Minecraft name to be whitelisted,
  their own or a friend's, and sees their requests' states; the maintainers see the requests
  waiting and the recent decisions, and approve, deny or remove.
- **Three modes of one image** (`MODE` `view`, `decide`, `packs`), each a container with only
  the mounts it needs: the one the family reaches with every page view cannot approve a name or
  change a pack.
- The files the host's scripts already read (`requests.json`, `decisions.json`, the packs
  folder and its `CURRENT.txt`), so `minecraft-pack` and `minecraft-whitelist` need no change;
  the old pages' addresses lead to the new ones.
- English, German and Polish by the browser's language; light and dark; no JavaScript and no
  external asset; Flask with Jinja templates, served by gunicorn.
- Groups checked by each mode from the forward authentication's headers, a token per form,
  uploads streamed with size, disk-space and time limits, a strict Content Security Policy.
- The image `git.ciepiela.org/dawid/minecraft-portal`, non-root, for a read-only root file
  system, with a health check; `:main` from main, `:X.Y.Z` and `:latest` from a release.
