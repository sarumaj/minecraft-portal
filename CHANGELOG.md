# Changelog

All notable changes to this project are documented in this file. The release bot
writes each version's section from the commits (Conventional Commits) and the hand-written
Unreleased section.

<!-- markdownlint-disable MD013 -->

## Unreleased

## 0.15.0 - 2026-12-31

### Added

- **servers:** a memory tier's choice says its memory and what it suits

### Fixed

- the review's findings on the tier memory and the field width
- **look:** one content width for every page, so a server's tabs never change it

## 0.14.0 - 2026-12-30

### Added

- **resource pack:** a server has a resource pack page of its own (its tab beside Options, for its managers and the maintainers): what the server offers players now (from its own `server.properties`: a pack's address, whether players must accept it; a modpack's own pack is shown as the server's), and, where the host applies one (servers-status `resource_packs`, with `MODS_DIR`), one resource pack chosen from Modrinth for the server's Minecraft version: search, a pack's versions with their size (a file over Minecraft's 250 MiB or not on Modrinth's CDN is not offered), choose one, say whether players must accept it and the message they are asked with, remove it. The choice is kept beside the mods list (`mods/<id>/resourcepack.json`, written by `control` from a signed offer on `/server/mods?page=resourcepack`: no new route); the host checks the file's SHA-1 once and sets it at the next start, and the page shows its word (waiting, being checked, ready for the next start, offered, refused and why: control-status `server.resource_pack`). The server page tells everyone which pack the server offers and whether it is required.

### Changed

- **options:** the resource pack's address fields (address, SHA-1, must accept) moved from the options page to the resource pack page; the requests are unchanged.

## 0.13.0 - 2026-12-30

### Added

- **look:** every time a page shows is in the reader's time zone ("2026-12-14 11:22" in Berlin instead of "2026-12-14 10:22 UTC"; a sleep's "at 11:22"): the portal writes it as a `<time>` with its UTC `datetime` and the page's script shows it in the browser's zone, the UTC text as its tooltip; without the script the UTC text stays. The texts sent by `/progress` and the backups' day headings stay in UTC.
- **lists:** every list that can get long shows 25 rows at a time with one pager under it (Previous, the page numbers, Next; in the same place on every page, disabled at either end; the current page marked with `aria-current`): Modrinth's search results (paged by Modrinth's offset), the mods, a mod's or modpack's versions, a folder's files, the backups, the players online, operators, bans, banned addresses, the whitelist, the mods players need, the join requests waiting, managers, roles, accounts, recent actions, uploaded modpacks, imports, deleted servers and the servers list. The page is in the address (`?<list>-page=N`), so the pager works without script; with it the pages turn without loading again, and the page and filter come back after a reload or a form sent from the list. A list of more than ten gets a filter box (script only) that shows the matching rows from the first page and says how many match. The backups are grouped by day, the mods by kind when a server has more than one.
- **servers:** the memory tier is offered where the host says it takes one (servers-status `servers.<id>.tier_change`, optional): `true` also on a server the host manages itself (main after its hand-over), `false` nowhere; without the field, as before, on the self-service servers (`kind` `panel`) alone. A tier request the host refused (`not_allowed`) says why: the host does not change that server's memory from here.

### Changed

- **options:** every setting of a server is on its options page, in one form saved by the button inside its last card: the basics (difficulty and default game mode, applying at once, PvP, the distances, the most players) moved there from the server page, which shows them as they are with "Change them on Options". Each group says once when its changes apply instead of every field; a field says only what differs (set by the administrator, a value asked for) and its hint comes below it, so a row's fields line up. A setting the server has not reported reads "(as the server has it)" (nothing is sent for it) instead of "(not known)".
- **server:** a busy server's page is about half as long: the status card shows ten faces and how many more; the players card's lists (online, operators, bans, banned addresses) are folded with their counts when longer than ten, the form for someone not online ("Someone not online", with the reset of a player's data) is folded; the five newest requests are shown and the earlier ones folded; the usage card is left out while the server does not run.
- **files:** the files page shows the files as a tree instead of one long list: a folder each (`world/datapacks/` as one), with how many files it holds, its folders before its files, each file's size at the right; the top folders open, the others closed. With the script the tab keeps the folders as they were opened or closed, also when the page loads again, and offers "Open all folders" and "Close all folders". The host's `index.json` is unchanged.
- **logs:** the log page shows the log (headed "The server's output", no longer the server's title again), then the console, then "Share the log". The log and the console's recent commands keep one height (with the screen's height, capped) and scroll inside, so new lines and answers never push the page below them down; the answers stay where their reader scrolled when they refresh. After "Send" the page comes back at the console, with the answer (sent, or why it was refused) in the console card rather than at the top of the page.
- **versions:** the software `vanilla` is called "Vanilla (Fabric)" wherever the pages offer or show it (the pickers on the pack page and `/new`, the servers list, the server page, the pack page), with what it is beside the pickers: "Fabric with only the essentials. Vanilla clients can join, and you can add Fabric mods." The texts that said vanilla runs without mods say so too. The value in the requests and files stays `vanilla`.

### Fixed

- **states:** what the pages show in states the review had no data for: a deleted server the host is bringing back says "Being brought back" instead of offering "Bring it back" again; a server being made or deleted (or whose making went wrong) is headed "Being made", "Being deleted", "Went wrong" instead of "Not known yet" or a game state such as "Sleeping … Wake it up"; a lifecycle request that waits or runs no longer adds "No details." or "Under way." to its badge and bar, nor "by oscar, ?" without a time (an import waiting says "Waiting for the server to take it" once); the access page shows a request's bar as the servers page does; the modpack and import pages show an unfinished upload of their folder with its percent and that it goes on in the browser that began it (only that browser's page said so before); a form's refusal is in the warning's colours instead of the success's green; the authenticator step of a password sign-in takes the focus, says the code changes every 30 seconds, what to do when the app is lost, and links back to the other ways to sign in.
- **look:** small fixes of the review: on a computer a server's pages have their own row in the top bar, so "under way" keeps one place beside the person; the log, mods, files, backups and access pages are wider on a large screen (a confirmation opened in a row still opens below the row's buttons); the servers, log and modpack pages have their heading in their first card, as the others; a heading after a list or a form has room above it; the files have a folder icon of their own; the console's "/" is framed and as high as its field; the dark colour codes in the MOTD legend are on a light chip; the accounts page's tick boxes and the links in rows and "back" links are at least 24 px high; a phone's big buttons keep their label on one line; the servers' limit reads "Servers now: 7; at most 4 may exist."; the memory and title fields no longer repeat their card's heading ("Memory tier", "New title"); the roles page takes back a role on one server too; the profile's "Save the password" is green, and the account is shown only when it is not the name; `/profile/totp` of a sign-in that cannot add an authenticator goes to the profile instead of "no such page".
- **mods:** a mod's page marks what comes with the modpack the server runs ("in the modpack": the Modrinth projects of the running upload's index, by their files' `cdn.modrinth.com` addresses); a project the mod does not work with that comes with the modpack gets the red warning, as one on the list does, and a mod the modpack has already says so. The warnings are red (danger) callouts.
- **texts:** the texts say what really runs: Paper and Purpur say their plugins are found and added on the Mods page (no longer "the panel does not manage plugins yet"); the modpack upload says up front that it takes a Fabric modpack; a modpack fetched from Modrinth says it switches the server a few minutes later, after a backup of the world, as an upload does (it said "used at the next start"); "next start" everywhere (the settings badge said "next restart"); the zone above the managers' cards reads "Managing the server" (moderators and managers saw "For the maintainers"); a maintainer is told that the portal's and the host's logs say why instead of "tell a maintainer"; the sleep line names the keep-awake time only when it differs from the sleep time; an error's link says where it goes ("Back to the servers", "Back to the front page").

- **confirmations:** one pattern for every action that hurts: Kick, taking back a manager or a role (access and roles pages), disabling an account, taking a shared log down and fetching a modpack from Modrinth now open the red confirmation first, which says what happens (a fetched modpack becomes the newest upload and the server switches to it a few minutes later, after a backup of the world) and whose red button names whom or what it hits ("Kick Player_03", "Disable Sam", "Fetch 2.4.0 and switch"). Switching to Vanilla (Fabric) after typing the server's name is a red button; an account's rename is the same disclosure, plain instead of red.
- **look:** on a phone the top bar's grass edge stays under the bar instead of being drawn across the page one screen down (the bar is no longer sticky there, so the edge kept to the window).
- **join:** those who decide find the requests waiting right below their own card: their own request form is folded away for them ("Ask for a name to be let in"), as it is for anyone who has asked already ("Ask for another name", so a second click does not send a second request), and "Let a name in" with the server's whitelist comes after the decisions. A whitelist or a list of mods players need of more than 10 is folded with its count; "added on the server" is a short mark, explained once. A request's row says who asked and when once ("asked by alice for themselves, (its date)") instead of twice.
- **servers:** "Duplicate the server" is no longer offered at the servers' limit or while the host says the disk is too full: the card says why (as `/new` does) instead of a form whose request could only fail.
- **profile:** a sign-in without a mail address no longer gets crash-mail choices and a Save that could only fail: the hint alone, the form only while a choice made before can be stopped.
- **look:** on a phone the top bar no longer covers a third of the screen: a server's pages sit behind one "Menu" button that names the page shown (a checkbox's label, no script; opened by a tap or the keyboard), and the bar scrolls away with the page. The server switcher is never wider than the screen (its list shrinks, "Go" stays in view; on a phone on a row of its own), the server strip is more compact there, and a long badge ("Changed settings apply at the next restart") or a long title or address wraps instead of running off the screen.
- **lists:** a list's buttons keep to one place at each row's right edge in every list (mods and their search, Modrinth's modpacks, a mod's versions, players online, operators, bans, banned addresses, backups, uploaded modpacks, access, roles, join requests, accounts), whatever the row's text; on a narrow screen they go below the text, still at the right. A confirmation opened in a row ("Remove…", "Ban…") keeps the row's buttons together on one line and opens below them, instead of stacking them. Why a player can only be made operator is said in the player's row, and once above the list for those nobody is known to play as, instead of between the buttons of every row.

## 0.12.0 - 2026-12-29

### Added

- **servers:** what each server runs is shown: its Minecraft version and software ("Minecraft 1.21.11 · Fabric", "Vanilla") on the servers list, the server page (with the loader's version, and that vanilla needs no mods) and the pack page; the front page shows the version alone. It comes from what the host observes (the control status's `version`, optional `software`, `loader`, `loader_version`; `CURRENT.txt`'s `The server runs vanilla <version>`; the running upload's index; the mod target), each source filling only what the ones before leave unknown.
- **packs:** a server on vanilla (no modpack) says so on the pack page, and every upload may then be deleted; a vanilla choice (`VANILLA.json`) newer than the newest upload marks no upload as next and says the server switches to vanilla.
- **failures:** a crash of the running server (the host's result of kind `crash`) and finer causes say what happened and what to do: `downgrade` (a world newer than the modpack), `bad_choice`, `unsupported_version`, `port_in_use`, `world_corrupt`, `mod_crash` (with the mod), `watchdog` (the server hung); a failure without a finer cause says what to do for its reason (instead of the modpack advice for every failure).
- **logs:** a new permission `server.log` (admins, owners, managers) and the host's redacted lines around a failure (`SERVER_LOGS_DIR`, `<id>/failure.json`, its `finished_at` the result's) in the failure's alert: numbered, errors and warnings marked; the portal masks addresses, mail addresses and secrets once more.
- **usage:** CPU, memory and ticks per second on the server page while it runs, each with a sparkline of the last minutes, refreshed in place (`/s/<id>/usage`), from the host's samples (`SERVER_STATS_DIR`, `<id>/stats.json`); a new permission `server.stats` (players and above, not viewers).
- **logs:** a log page per server (`/s/<id>/log`, "Log" in the server's menu, for `server.log`): the host's redacted tail of the server's output (`<id>/latest.json`, at most 500 lines), numbered, errors and warnings marked, refreshed every 5 s while it runs and kept at its end unless scrolled up, the errors and warnings alone on asking, and a download as text.
- **console:** a live console on the log page (`server.console`: admins and owners any command, managers those of `console_allowlist.txt`; host-managed servers admins alone): one line, checked, at most 10 a minute and 100 an hour per person and server, audited (the request with who and role, a line on stderr), left for the host as a control request (`action` `command`) whose answer (`output`, masked) the page lists, refreshed in place.
- **packs:** "Run without a modpack" on the pack page for the maintainers: vanilla on a Minecraft version the host offers (`servers-status` `vanilla.versions`, newest first, its `default` selected; without the key "the newest the server supports"), written as `VANILLA.json` by the packs mode (`POST /packs/software` with `software` `vanilla`, a new path for the proxy's packs rule), and "Back to the newest modpack" (the choice removed). A version the host does not list is refused.
- **servers:** `/new` offers vanilla's versions for a server that copies no modpack: the create request gains `software` `vanilla` and `version` (never beside `pack_from`).
- **servers:** the world's version (the control status's optional `world_version`) is shown on the server page; the pickers grey out the versions older than it, and the pack page explains that Minecraft cannot go back and what to do instead.
- **versions:** Paper and Purpur beside vanilla where the host offers them (`servers-status` `paper`, `purpur`): the pack page's picker and `/new` group the versions by software; a Paper or Purpur choice is written as `SOFTWARE.json` (vanilla stays `VANILLA.json`, at most one of the two), and the create request's `software` may be `paper` or `purpur`. A Paper or Purpur server says so on the pack page (plugins, not mods; an upload switches it to that modpack), and the server page names its build.
- **versions:** a switch of software or version (an update) needs the server's name typed and is refused when it is older than the world (the control status's `world_version`, when the packs mode has it mounted, read only and optional).
- **options:** an options page (`/s/<id>/options`, managers and maintainers) with the settings of `server.properties` beyond the server page's: hardcore, forced game mode, command blocks, flight, spawn protection, the Nether, monsters, animals, villagers, the message of the day (two lines, `§` codes, a preview in Minecraft's colours) and a resource pack (https address, SHA-1, required). It shows what the server's own `server.properties` says (the control status's optional `settings.properties`), marks a value asked for that applies at the next start, and leaves out what the server's version lacks; without that part it shows the values asked for. Only owners and admins switch command blocks on. The settings request carries the new keys; the free texts are checked before they are sent.
- **players:** a server's managers let a name in at once on the join page (a request in their name and its approval: the whitelist job needs nothing new) and see the server's own whitelist (the control status's optional `players.whitelist`), names added on the server marked. A ban takes an optional reason (`reason`, one line of up to 100 characters); the ban list shows when, by whom and why from the server's own `banned-players.json` (`players.ban_list`, optional; else the names as before). The server's owner and the admins ban an online player's address (`ban_ip`), see the banned addresses (`players.ip_bans`) and lift one (`pardon_ip`), and delete one player's data while the server is stopped, the name typed again (`reset_player`); these requests carry the `role`.
- **sleep:** the server page says when an empty server goes to sleep ("at 10:15 UTC (in 12 min)", from the control status's optional `sleeps_at`, else `empty_since` plus `sleep_minutes`), and who may start it can keep it awake 15 more minutes (`POST /server/start` with `awake=1`, a `keep_awake` control request; at most 4 an hour per person, one at a time, only while the host reports `sleeps_at`). It names who started the server, a player joining in Minecraft too (a start with `by` `join`, `via` `join`, `player`: the host's wake on join), and says that joining wakes it while `servers-status` has `wake_on_join`.
- **worlds:** "Back up and download" on the backups page (`POST /backups/create` with `download=1`): a backup as any other, whose download the page offers once the host lists it done (the archive its request entry names in the optional `backup`, else the newest made since). The import page shows the world as the host reads it (the control status's optional `server.world`: seed, type, structures, dimensions) and, for the owner and admins, "New world" (a seed or a random one, or the world's own; normal, superflat, large biomes or amplified; structures) and "Reset the Nether" / "Reset the End", each with the server's name typed, as `new_world` and `reset_dimension` control requests on a new control path `POST /server/world` (the proxy's control rule gains it); the forms show only with the host's `world` part.
- **gamerules:** a game rules editor on the options page: the common rules (keep inventory, daylight and weather cycles, mob spawning and griefing, fire spread, damage kinds, raids, patrols, traders, sleeping percentage, random tick speed, spawn radius) as the server has them (the control status's optional `settings.gamerules`, either spelling: `keepInventory` or `keep_inventory`, and the names Minecraft 1.21.11 gave some, such as `advance_time`, `spawn_phantoms`, `block_drops`, `respawn_radius`), sent as a `gamerules` control request with the rules changed (`/server/settings?page=options`, `kind=gamerules`; no new proxy path); the host applies them at once while the server runs, else at its next start. Settings forms take up to 64 fields.
- **backups:** a backup now may take a name (`label`, up to 40 plain characters, checked), kept by the host in the archive's name (`<time>-manual-<name>.tar.gz`) and shown on the backups page; the host's backups made when the server stopped or went to sleep (`-stop`, `-sleep`) are listed as such.
- **content:** data packs and plugins on a server's mods list where the host takes them (servers-status `mods.kinds`; a Paper or Purpur server reports its software as the loader and searches Modrinth's plugins for `paper`, `spigot`, `bukkit`, on Purpur `purpur`), each entry with its `kind` (`mod`, `datapack`, `plugin`; missing: `mod`). A found project's "Add…" opens its page, which shows what its newest fitting version needs before it is added (required ones come with it, optional ones, incompatible ones marked, with a warning when one is on the list). A pinned entry with a newer fitting version is marked "Newer" for the managers (at most 10 asked a page view). Where the host fetches them (`modpack_fetch`), the maintainers browse Modrinth's Fabric modpacks (`/s/<id>/modpacks`) and pick a version whose file fits the upload cap: a signed request `POST /packs/modrinth` (a new path for the proxy's packs rule) written as `packs/<id>/FETCH.json` for the host, which downloads and checks it and places it as an upload; the pack page shows the fetch and the host's result (`FETCH.result.json`).
- **roles:** a moderator role per server, between manager and player (granted by admins and the server's owner on its access page; nothing on a host-managed server): start, stop, restart, the log, kick, ban and pardon, a backup now and its download; no settings, operators, mods, sign-ups, console or access. New permissions `server.worlds` (a new world, the Nether or End reset; owners and admins, split from `server.import`) and `server.files` (owners and admins).
- **files:** a files page per server (`/s/<id>/files`, `server.files`: owners and admins; with `SERVER_FILES_DIR`) listing the host's copy of its allowlisted folders (`config/`, `world/datapacks/`; never mods, code or names that may hold a secret) and showing a text file of at most 64 KB, read without following links and only at the version the host's index names; an edit (`POST /server/files`, a new path for the proxy's control rule) checks the version shown and the text, leaves the text beside a `file_write` control request for the host, which checks it all again and writes it.
- **icon:** a server icon on the options page (`server.settings`; while the host's `servers-status` says `icon`): a PNG of exactly 64 × 64 pixels, uploaded to the packs mode's new `POST /packs/icon`, checked strictly (signature, every chunk's CRC, colour type and depth, not interlaced, its image data inflating to exactly its rows) and drawn again as an 8-bit RGBA PNG of IHDR, IDAT and IEND alone, kept as `packs/<id>/ICON.png` for the host to copy in as `server-icon.png`; shown at `/s/<id>/icon.png`; removable.
- **logs:** "Share the log" on the log page (new permission `server.log.share`: managers, owners, admins; `MCLOGS_API`): every redacted line (the whole log's view, while the portal may write) sent to mclo.gs after an explicit confirmation, 5 an hour each, the answer's address checked; each share's link listed to the person for a day with "Take it down" (mclo.gs' delete token kept in memory).
- **profile:** crash mails on the profile (while the host's `servers-status` says `crash_mails`): never, for the servers one owns, or also those one manages, to the sign-in's address (a local account's once verified), kept in `PROFILES_DIR/notifications.json` for the host's monitor, which checks ownership itself and sends them.
- **servers:** "Duplicate the server" on the access page (new permission `server.duplicate`: owners, admins; while the host's `servers-status` says `duplicate`): a new server's name and title, checked as a creation's, left as the lifecycle action `duplicate` (`server`, `instance`, `name`, `title`; new proxy path `/servers/duplicate`) for the host to copy the server with its world; the docker backend's engine answers it `not_allowed`.
- **live:** live updates: a new mode `live` (a seventh container) answers `GET /live` with Server-Sent Events for a page (`progress`, `usage`, `console`, `log`), fed by inotify on the host's read-only folders (a stat poll each second where it cannot watch), so a state change, a usage sample, a console answer or a log line shows in well under a second; `progress`, `usage` and `console` carry no data (the page asks its permission-checked parts), `log` carries the new lines of the host's new append-only tail (`server-logs/<id>/live-<instance>.log`, rotated to `.1`, read again after a rotation, resumed by `Last-Event-ID`). Auth as every mode, topics filtered by permission, rights checked again every 30 s, `LIVE_PER_PERSON` (429) and `LIVE_CONNECTIONS` (503) streams, a heartbeat every 15 s, streams of `LIVE_SECONDS`; gunicorn threads of its own, so `view` keeps its threads. `view`'s pages open the stream with `LIVE=1` and keep polling beside it (slower) and without it; the log page shows the append-only tail's lines when the host writes one.
- **live:** a browser test of the live updates (`make browser-test`, CI's new job `browser`): headless Chromium driven by Playwright (its image pinned by digest) against `view` with `LIVE=1` and the `live` mode in Docker Compose, the host's files changed on disk while a page is open: the usage card, a progress bar, the log's new lines and the console refresh within 2 s without a reload (a new state by the page's reload); the polling still updates with the live mode down; an ended stream resumes with `Last-Event-ID`, a tab shown again with `?last=`; a reset loads the log anew; one person's stream gets nothing of another's server.
- **sign-up:** a local account's sign-up request carries the account's mail address once verified (`requested_by_email`, with the new `requested_by_email_verified` `true`; `false` for the proxy's address and in a request without one), so the host's whitelist job mails a friend whose request was approved without a copy of the portal's database; a request without the new key (written before) reads as not verified.

### Fixed

- **live:** a log to begin anew (a reset) while the reader had scrolled up in it, or whose ask failed, is no longer left with a gap: it is asked again at its own pace and at once when the reader is back at its end, and the stream's lines wait for it.
- **live:** a stream lost for good (the live mode gone) no longer leaves the page's parts asking once a minute: they go back to their own pace at once (the log every 5 s).
- **progress:** a failure's alert is red again (the message style had painted it green).

### Dependencies

- compile requirements.txt with Python 3.15, as CI does
- update all non-major dependencies

## 0.11.0 - 2026-12-28

### Added

- **uploads:** pack and world uploads are resumable: the script sends the file in 8 MiB chunks, each with its SHA-256, to the same writer address with a `step` (`start`, `chunk`, `status`, `finish`, `abort`; no new proxy rule), and the writer keeps them (`.resume-<id>-<size>[.mrpack]`, hidden). A lost connection pauses and resumes by itself; after a reload, another page or a closed tab the page offers to go on (the ticket kept in `localStorage`) and the same file chosen again (name, size, first and last MiB checked; for a world also the parts and player chosen) goes on from where it stopped. While an upload runs, the page's other links and forms open in a new tab; the top bar of every page lists unfinished uploads (uploading or paused, with their percent) to whoever may upload there. Tickets are signed and bound to the person, server, instance and writer for a day; at most three unfinished uploads per server and writer, their room kept from every other upload; unused ones removed after a day (at the next upload). Without the script, or without `crypto.subtle`, the form posts as before.

- **progress:** what is under way follows the person: the top bar of every page of the signed-in lists the operations under way they may see (a server starting or being changed, a backup or a restore not finished; for the maintainers also the imports and lifecycle requests) with stage, percent and a link to the page that shows it, made with the page (so it is there after another page or a reload, also without script) and kept up to date by the script. The backups page shows a backup or restore under way with its bar.
- **progress:** the host's progress object takes optional `step`/`steps`, `done`/`total` with a `unit` (`files`, `mods`, `mb`, `chunks`) and `eta` (seconds left): shown as "Step 3 of 6: …", "12 of 40 mods." and "About 2 min left."; a new stage `install` ("Downloading the modpack's files"); `done` of `total` fills the bar when the host gives no percent. Every field is checked alone; a host that writes fewer shows less (README, File contracts).
- **progress:** a host job that failed says so: the host's optional `result` of a server's last job (`control-status`, `kind`, `state`, `stage`, `reason`, `rolled_back_to`, `finished_at`) is shown for a day, until dismissed, as an alert on the server page (a modpack switch's also on the modpack page) and in the top bar's list: what failed, at which step, why in plain words, the pack it went back to and what to do. The pack job's `.failed` marker is shown the same way (the pack that did not start), also without a `result`.
- **progress:** no endless spinner: a progress whose `updated` is older than its step's `step_max` (default ten minutes) shows "No news from the server since …" with what to do, and its bar stops moving.
- **pages:** a form sent says "Sending…" on its button and is not sent twice; the control mode refuses a second stop, restart, backup or restore of a server while one is not finished ("That is asked for already").
- **pages:** a control request just sent shows on the server page (and the backups page) as "Sent: waiting for the server to take it" (after the job under way, if one runs; with since when after five minutes) until the host's status lists it (`&c=<id>` in the form's answer); the page polls meanwhile.
- **pages:** the backups page shows a row for a backup being made until its file is there; a restore leads to the server page, which shows how it goes; the access and deleted servers' pages refresh themselves until the host has answered their request.
- **pages:** a page reloads for news no more while the person types, has changed a field or has a confirmation open: it says "This page has news" with a button instead; an ended sign-in says so and stops the updates.
- **pages:** polling slows down (at last once a minute) instead of stopping after half an hour, also after a failed ask; a page with nothing under way looks again every minute, so a start by someone else, players joining, a request the host took or a new backup shows by itself. `/progress` reports `requests-<id>`, `players-<id>` (a number), `backups-<id>` and `lifecycle-<id>` beside the states before.
- **pages:** a hidden tab no longer polls; when it is shown again (or a page comes back from the back-forward cache) it asks `/progress` at once and its half hour of polling starts anew, so a page left for a while catches up.

### Changed

- **mods:** the mods page comes at once: the most downloaded come after it from Modrinth (the script; without it a link), the search form says "Searching Modrinth…", and only a call Modrinth is asked counts toward a person's limit (a kept answer is free), also on a mod's page.
- **servers:** "Restart now to apply" beside the settings and the mods list that wait for a restart, for whoever may restart the server, while it runs; while it sleeps, that the change applies when it wakes up.
- **servers:** the stop, restart and start texts say what happens and how long it takes (the players' warning, the save, a minute or two, several minutes with many mods); the players' countdown (the host's `drain` step with `ends_at`) is counted down to the second.
- **progress:** a failure's finer cause from the host's result (`detail`: `oom`, `java_version`, `missing_dependency`, `incompatible_mod`, with the `mod` it names) is said in plain words with what to do (a bigger memory tier, the mod to add or remove); another detail adds nothing.
- **join:** the requester's own requests are watched: a decision shows without a reload, with "Approved: the name may join now".
- **accounts:** the sign-in link's answer says when it arrives, how long it holds, the spam folder and the limit; an unverified address gets "Send the verification link again" on the profile; the accounts page shows the admins when the last mail could not be sent.
- **accounts:** a passkey page open longer than its challenge holds is renewed before the ceremony (and says so); a line says "Waiting for your passkey" and "Checking it…"; the issuer's configuration and keys are fetched when the worker starts, and a failed sign-in offers "Sign in again".
- **downloads:** a pack or backup download can resume (`Accept-Ranges`, `Range` and `If-Range` against its `ETag`, 206/416), and its deadline grows with its size (100 kB/s at least), so a large backup is no longer cut at an hour.

### Fixed

- **progress:** a stage's text with an apostrophe ("Starting the server's container") is no longer escaped twice on the pages and in `/progress`.

## 0.10.0 - 2026-12-27

### Changed

- **accounts:** the sign-in page shows every way to sign in (the issuer, a passkey, Discord, a password, a mailed link) as the same full-width button in one column, each with its icon (decorative; the label stays); "Sign in with Discord" (and "Link my Discord account" on the invite page and the profile) carries Discord's own symbol in white on its Blurple (#5865F2), inline from Discord's brand kit, unchanged.

### Fixed

- **pages:** an element marked `hidden` stays hidden whatever its class shows: the passkey button and its "did not work" note no longer appear before the script (or without one).

### Dependencies

- compile requirements.txt from requirements.in with pip-compile, with hashes
- bracex 3.4, which wcmatch 13.0.2 requires
- update dependency wcmatch to v13.0.2

## 0.9.0 - 2026-12-27

### Added

- **accounts:** Discord as a fourth way to sign in for invited friends (generic OAuth2 providers, a Discord preset; `OAUTH2_DISCORD_CLIENT_ID`, `OAUTH2_DISCORD_CLIENT_SECRET_FILE`, optional `OAUTH2_DISCORD_REDIRECT_URI`, by default `<PUBLIC_URL>/auth/discord/callback`): linked while accepting an invite (its page's form) or from the profile (with the password), then "Sign in with Discord"; the code flow with PKCE and state (used once), the scope `identify`, the stable user id alone kept (the token used once, never stored), one id per account; unlinked by the friend or an admin; never an open sign-up.
- **roles:** roles and permissions (README, Roles and permissions): fixed roles admin (global), owner, manager (per server), player and viewer (per server or global), a permission per action, and one check, `allowed(person, permission, server)`, asked by every page, every writer and the docker backend's engine, answered by Casbin (`pycasbin` 2.8.0, the model RBAC with domains; the model and the roles' permissions fixed in the package). Admins grant owner, manager, player and viewer on a server's access page and the global player and viewer on `/roles`; a server's owner grants manager, player and viewer there. The grants live in the portal's SQLite database (`PORTAL_DB`, `view` alone, one transaction per change) and reach every container as a policy snapshot of Casbin's lines alone (`POLICY_FILE`, renamed into place, loaded again when it changes). Without both, nothing changes: the groups and the host's `servers-status` decide as before.
- **progress:** long operations show how far they are when the host reports it: an optional `progress` object (`stage`, `percent`, `started_at`, `message`) on an import (`import-status`), a server that starts or is being changed (`control-status`) and a lifecycle request (`servers-status`). The server page, the servers' cards, the import page and the servers page's requests show the stage's fixed text, a bar and the time taken; without it the pages are as before, with a bar without stage while something waits or runs.
- **pages:** a page with something under way refreshes itself: the portal's own script (`/static/portal.js`, `script-src 'self'`, never inline) asks the new `GET /progress` (JSON, the signed-in alone, nobody's name) every four seconds, updates the bars and reloads when an operation ends or begins or the state of what the page shows changes (never during an upload); without script a `<noscript>` refresh every 15 seconds while an operation is shown. The pack and world uploads show their percent with the script. Every page still works without JavaScript.
- **mods:** a server's extra mods from Modrinth without a modpack upload each time (`MODS_DIR`, a folder per server; on for a server whose `servers-status` entry names a mod target, `"mods": {"loader", "minecraft"}`): the mods page (`/s/<id>/mods`) lists them for everyone signed in, with whether players need them too; its managers and the maintainers search Modrinth (filtered to the server's loader and Minecraft version, server-side mods only, icons from Modrinth's CDN), add, remove and pin a version (`/s/<id>/mods/<project>`). `control` writes `<id>/mods.json` (the new `POST /server/mods`: one more path for the proxy's control router) only from offers `view` signed; the host applies the list at the next start (itzg's `MODRINTH_PROJECTS`, built from the ids alone). The join page lists the mods players need. `view` calls Modrinth (`MODRINTH_API`, `MODRINTH_CONTACT` for the User-Agent) with its answers kept ten minutes and its calls limited. Without `MODS_DIR` or a target nothing changes.
- **accounts:** the portal's own accounts for people without one at the identity provider (`LOCAL_ACCOUNTS=1`, with `AUTH_MODE=oidc`): admins make them on `/accounts` with the servers they play on and send a one-time invite link (256 random bits, kept hashed, seven days, revocable; a new invite replaces a lost passkey); the friend makes a **passkey** (WebAuthn, standard library only: ES256 and RS256, user verification, origin and RP ID, challenge once, signature counter), the default, or a **password** (argon2id by argon2-cffi, `PASSWORD_MIN` and a bundled list of common passwords, lockout per account and per client, rehash on new parameters) with an optional **authenticator app** (TOTP), or, last and with `SMTP_*` set, uses a **sign-in link by mail** to a verified address (single use, 15 minutes, hashed, limited, no address told apart); and signs in on `/signin`, which offers the issuer's sign-in (`OIDC_NAME`) beside them. Admins see and revoke each method. Local accounts hold per-server roles alone, never an admin's or a global one; disabling, revoking or a new passkey ends their sessions in every container (the policy snapshot names them by id and generation). Rate limits and a lockout on the passkey sign-in.
- **servers:** operators and managers made clearer: next to "Make operator" what an operator is and that the server's management is given on its Access page; "Make operator and manager" where the player's person may be made manager (else why not); the Access page offers the operators whose person could manage the server.

### Changed

- **roles:** managers no longer restore backups (owners and admins do); a host-managed server (`"kind": "role"`) is managed by the admins alone (owner and manager count for nothing there, its host-reported managers too); an admin must be one in `people.json` too wherever it is there; admins may sign up like players.

### Fixed

- **accounts:** a session alone no longer adds, replaces or removes an authenticator app or changes the mail address (the password is asked; accounts without one get their address from an admin); adding an authenticator is bound to its setup and to the account, counts once, and a password sign-in without a code is refused once one is set; removing an address ends its sessions; a sign-in link asked for leaves the earlier ones valid; mail is sent apart from the answer (no address told apart by time); attempts at once count against the lockout; verification mails are limited.

## 0.8.0 - 2026-12-26

### Added

- **people:** the proxy's identity headers are settings (`HEADER_USER`, `HEADER_GROUPS`, `HEADER_EMAIL`, `HEADER_NAME`; defaults `Remote-User`, `Remote-Groups`, `Remote-Email`, `Remote-Name`), so a forward authentication other than Authelia's (oauth2-proxy's `X-Auth-Request-*`, …) works; only the four configured headers are read.
- **roles:** `ADMIN_GROUPS` and `PLAYER_GROUPS`, comma-separated lists: any one of them makes a maintainer, a player (in the headers and in `people.json`). Unset, they are `MAINTAINER_GROUP` and `FAMILY_GROUP` as before.
- **profile:** a profile page (`/profile`, from the name in the top bar) with who the sign-in says one is, and the person's own Minecraft names when the deployment sets `PROFILES_DIR` (`profiles.json`, written by `view`, read by `control`): at most five, each checked, held by one person alone, and looked up at Mojang's public profile API first (`MOJANG_CHECK`, default on, three seconds at most, answers kept; `0` for an offline install). The host's `people.json` wins where it names any; a profile's name counts for a start only on a sign-up its person made themselves, and the Join page offers it.
- **sign-in:** a built-in OpenID Connect sign-in as an alternative to the proxy's headers (`AUTH_MODE=oidc`; `proxy` stays the default): discovery, the code flow with PKCE (S256), state and nonce, the ID token checked whole (RS256 by the issuer's keys, or HS256 with the client secret when `OIDC_ALGORITHM` says so; iss, aud for this client alone, azp, exp, iat, nonce, sub), the userinfo's claims, a signed `__Host-` session cookie every mode reads (`SESSION_HOURS`), and the sign-out (a form with its token) with the logout at the issuer's `end_session_endpoint`. Settings `PUBLIC_URL`, `OIDC_ISSUER`, `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET_FILE`, `OIDC_SCOPES`, `OIDC_USER_CLAIM`, `OIDC_GROUPS_CLAIM`, `OIDC_ALGORITHM`, `SESSION_HOURS`. Only the standard library.
- **servers:** a built-in Docker backend (`SERVER_BACKEND=docker`; `files` stays the default): a seventh container, `MODE=engine`, does the host's servers and control jobs itself through the Docker Engine API (a docker-socket-proxy's `DOCKER_URL`, never the raw socket): create, start, stop, restart, delete with its grace period, undelete, purge, tier, title, grants, with itzg/minecraft-server containers (the tier's memory, the approved names as whitelist, one at a time, autostop when empty), hardened (no capabilities, no-new-privileges, memory and process limits). The file contract stays the interface both backends meet, so view and the writers are unchanged and never reach Docker; the engine re-checks every request (people.json, replays, instances, limits) and touches only its own labelled containers. README: Docker backend, with the trade-offs.

## 0.7.1 - 2026-12-26

### Fixed

- **servers:** a server the host manages itself (`servers-status`'s new `"kind": "role"`; without the field, `main`) offers no deletion and no tier change, and a crafted one is refused before anything is written (`host_managed`): the host refused them (`not_allowed`) while the portal said the server was being deleted.
- **view:** the icon (`/icon`, `/favicon.ico`) answers with `Cross-Origin-Resource-Policy: cross-origin`, so other sites (a start page's card) can show it; every other answer keeps `same-origin`.
- **servers:** after a creation, deletion or undeletion the message says it was requested and the host checks it, never that it is under way; the page it leads to shows the host's answer to that request (waiting, under way, done, or not done with the reason in plain words).

## 0.7.0 - 2026-12-25

### Added

- **servers:** self-service (design step 2): a sixth mode, `servers`, that writes only lifecycle requests (`server-requests/<id>.json`, `"v": 1`) for the host's `minecraft-servers`: create, delete (the name typed; 14 days' grace, no purge), undelete, grant, revoke, transfer, tier and title. Maintainers alone make servers; a server's managers may change its title. Strict checks before anything is written: the name rule (a DNS label of 3 to 20, no `--`), the reserved names (plus `RESERVED_SERVERS`), the title's characters, the host's tiers, the people `people.json` offers, the instances, at most four servers and five waiting requests. The request contract is in the README (File contracts).
- New pages: `/new` (a new server), `/deleted` (the deleted servers in their grace period) and `/s/<id>/access` (owner, managers, tier, title, deletion); the servers page links them for the maintainers and lists the lifecycle requests with the host's states, and each card has its start.
- One server runs at a time: while another runs, the server page and the cards name it with its players, and offer "Stop it and start this one" (a start with `replace`) to its managers and the maintainers, and to anyone once it has been empty `REPLACE_EMPTY_MINUTES` (3); the others see when it will sleep.
- The current modpack downloads without signing in at `/p/<id>.mrpack` (owner decision), with a "Download the modpack" button on the public front page; only an active server's current pack, never another file.
- Every page works with a `servers-status` that lacks the new fields (`limits`, `deleted`, `requests`, `running.players`, `running.empty_since`).

### Fixed

- The footer stays at the bottom of the window on short pages (phone and desktop).
- The public front page's tab title no longer repeats the site's name ("Minecraft · Minecraft").

## 0.6.0 - 2026-12-24

### Added

- A new look, Minecraft's own interface: pixel borders, bevelled buttons, grass and dirt, 8×8 icons, a status scene per server state with the start's words by state ("Wake the server up", "Start the server", "Try to start it"), players as faces with an XP-style bar, the maintainers' area set apart, light and dark, phone first, no motion with reduced motion. The headings' font Pixelify Sans (SIL OFL 1.1) is served by the portal (`font-src 'self'`).
- Every destructive action asks first: stop, restart, ban (also of a typed name), remove (on the join page, a direct button before), delete, restore, an import's cancel.
- A public front page at `/` (owner decision): the servers' titles, addresses, states and player counts, how to join and Sign in, no names; cached and rate-limited, never reading the proxy's headers. The servers page moves to `/servers`; `/signin` (behind the sign-in) leads there. The README names the exact paths the proxy may route without its sign-in.

## 0.5.0 - 2026-12-24

### Added

- **servers:** several servers. Which there are comes from the host's `servers-status`
  (`SERVERS_STATUS_FILE`, `"v": 1`, read on every request) instead of `SERVERS`: the servers page
  (`/`) and each server's pages under `/s/<id>/` (the server page, `packs`, `join`, `import`,
  `backups` and the downloads), with the server's title, address and the person's role, and a
  server switcher in the header. Every form names its server and instance (an upload's in its
  address), refused for a deleted and remade server (`stale_instance`) or one not `active`.
- **roles:** per server, from `servers-status` and the role's `people.json` (`PEOPLE_FILE`):
  the owner, the managers (start, stop, restart, settings, players, sign-up decisions, backups,
  restores; no packs, no imports) and the maintainers on every server. A server starts for its
  whitelisted players (a sign-up of their own approved there, or one of their Minecraft names in
  `people.json`), its managers and the maintainers (owner decision 4). The inventory's names
  (`RESERVED`) are main's alone. The last backup before a deletion (`-final`) is the
  maintainers' alone.
- **read-only:** `READ_ONLY=1`, a `servers-status` older than five minutes or none (then the
  servers of `SERVERS`) show every page without a form and take no request; a host's file of
  another contract version is answered 503 "update pending".

### Changed

- **layout v2:** every per-function folder holds a folder per server (`<folder>/<id>/`):
  `REQUESTS_DIR`, `DECISIONS_DIR`, `SIGNUP_STATUS_DIR` and `IMPORT_STATUS_DIR` replace
  `REQUESTS_FILE`, `DECISIONS_FILE`, `STATUS_FILE` and `IMPORT_STATUS_FILE` (which now stop a
  container), and `PACKS_DIR`, `APPLIED_DIR`, `IMPORTS_DIR` and `BACKUPS_DIR` hold a folder per
  server. New mounts `/data/servers-status` (all modes) and `/data/people` (`view`, `decide`,
  `control`), and the sign-ups read-only for `control`. The sign-ups, decisions, imports and
  control requests name the server's `instance`. The addresses of 0.4 (`/server`, `/join`,
  `/join/admin`, `/import`, `/backups[/<name>]`, `/packs/<name>`, `/files`, `/download`) lead to
  main's pages for good (301). Needs the HomeLab's layout v2 (README.md, Deployment).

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
