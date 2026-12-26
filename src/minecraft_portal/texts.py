"""The pages' words (the portal speaks English)."""

from __future__ import annotations

# Each text by its key; {name}-style fields are filled in escaped (ui.Words). {group} is the word for
# FAMILY_GROUP's people (GROUP_NOUN, plural or collective): it stands where no article or verb
# form depends on it, and never at a sentence's start.
TEXTS: dict[str, str] = {
    # The header, the footer and the pages' titles.
    "signed_in_as": "Signed in as {name}",
    "sign_out": "Sign out",
    "nav_pack": "Modpack",
    "nav_join": "Join",
    "nav_import": "Import",
    "pack_title": "Modpack",
    "join_title": "Join the Minecraft server",
    # The pack page.
    "pack_intro": (
        "The server runs the modpack below. Download it and import it in the Modrinth App (Add an instance,"
        " then Import or From file) to play with the same mods."
    ),
    "current_heading": "The server runs",
    "no_current": "The server has no modpack yet.",
    "unknown_current": "Which modpack the server runs is not known yet.",
    "download": "Download",
    "all_packs": "Uploaded modpacks",
    "no_packs": "No modpack has been uploaded yet.",
    "pack_meta": "{size}, uploaded {date}",
    "badge_current": "current",
    "badge_next": "next",
    "badge_failed": "failed",
    "next_hint": (
        "The server switches to the newest modpack a few minutes after its upload, after a backup of the" " world."
    ),
    "failed_hint": "The server did not start with the newest modpack; delete it to go back to the one before.",
    "upload_heading": "Upload a modpack",
    "upload_hint": (
        "A .mrpack file exported from the Modrinth App, at most {size}. The newest upload becomes the server's"
        " modpack a few minutes later; the world is backed up first."
    ),
    "file_label": "Modpack file (.mrpack)",
    "upload_button": "Upload",
    "delete": "Delete",
    "delete_confirm": "Delete for good",
    "delete_keep": "Keep it",
    "delete_what": "The file {name} is deleted for good; the server's own modpack stays.",
    "pack_step_open": "Open the Modrinth App",
    "pack_step_open_text": "Add an instance (the + on the left).",
    "pack_step_import": "Import",
    "pack_step_import_text": "Choose Import, then From file, and pick the downloaded .mrpack.",
    "pack_step_play": "Play",
    "pack_step_play_text": "Start the new instance and add the server's address under Multiplayer.",
    # The world import page (maintainers).
    "import_title": "Import a world",
    "import_intro": (
        "Bring a world from another Minecraft Java server here: its folder or its backup as a .zip or .tar.gz"
        " file. Within a few minutes the server checks the archive, backs the current world up, stops, puts the"
        " imported world in place and starts again; if it does not start, the world before comes back. The"
        " whitelist and the operators stay ours."
    ),
    "import_upload_heading": "Upload a world",
    "import_hint": (
        "A .zip, .tar.gz or .tgz file of at most {size}, with the world folder (the one with level.dat) at its"
        " top or one folder down, as hosts' backups have it. Players on the server are disconnected for the"
        " switch."
    ),
    "import_parts": "What to bring",
    "part_map": "The map (always)",
    "part_players": "Players' data: inventories, positions, advancements, statistics",
    "part_dimensions": "The Nether and the End",
    "part_mods": "Mods' world data (e.g. JourneyMap's)",
    "part_settings": "Settings: game rules and the old server's difficulty, game mode and the like (server.properties)",
    "import_player_label": "Your Minecraft name, for a singleplayer world or a Realm (optional)",
    "import_player_hint": (
        "A singleplayer world or a Realm's backup keeps its owner's inventory and position apart: with players"
        " chosen, they become this account's. Bedrock worlds cannot be imported: convert them to Java first"
        " (e.g. with Chunker)."
    ),
    "import_file_label": "Archive (.zip, .tar.gz)",
    "import_button": "Upload and import",
    "imports_heading": "Imports",
    "no_imports": "No world has been imported yet.",
    "import_meta": "{size}, uploaded by {user}, {date}",
    "import_brings": "Brings:",
    "short_map": "map",
    "short_players": "players",
    "short_dimensions": "Nether and End",
    "short_mods": "mods' data",
    "short_settings": "settings",
    "import_state_queued": "waiting",
    "import_state_running": "running",
    "import_state_done": "done",
    "import_state_failed": "failed",
    "import_state_cancelled": "cancelled",
    "import_cancel": "Cancel",
    "import_cancel_confirm": "Cancel this import",
    "import_cancel_keep": "Keep it waiting",
    "import_cancel_what": (
        "The server passes over this import and the world stays as it is; upload it again to import it later."
    ),
    "import_cancel_asked": "Cancelled; the server passes over it.",
    # The host's messages on an import (its status file).
    "is_waiting": "Waiting for the server to take it (a few minutes).",
    "is_running": "Under way: checking, backing up, switching. The server is away for a while.",
    "is_done": "The server runs the imported world.",
    "is_cancelled": "Cancelled before it began.",
    "is_bad_request": "The import's request could not be read; upload it again.",
    "is_bad_archive": "The file is no readable .zip or .tar.gz archive.",
    "is_unsafe_archive": "The archive holds links, special files or paths outside of itself; it was not unpacked.",
    "is_too_large": "Unpacked, the archive would be too large (or holds too many files); it was not unpacked.",
    "is_no_world": (
        "No world in the archive: no folder with level.dat and region/ at its top or one or two folders" " down."
    ),
    "is_ambiguous_world": "The archive holds more than one world; upload one alone.",
    "is_too_new": "The world is from a newer Minecraft than the server's; update the modpack first.",
    "is_unknown_version": "The world's or the server's Minecraft version could not be read; tell an administrator.",
    "is_no_space": "There is not enough space on the server's disk for the import and a backup; tell an administrator.",
    "is_unhealthy": "The server did not start with the imported world; the world before is back.",
    "is_rollback_failed": (
        "The import failed and the world before did not come back by itself; tell an administrator" " now."
    ),
    "is_error": "The import failed; the world before stays. Tell an administrator.",
    "is_bedrock_world": (
        "That is a Bedrock world; only Java worlds can be imported. Convert it to Java first (e.g. with Chunker)"
        " and upload the result."
    ),
    "is_unknown": "No details.",
    # The host's notes on an import.
    "in_offline_players": (
        "The old server ran in offline mode: its players' data does not match their accounts here and was" " left out."
    ),
    "in_no_players": "The archive had no players' data.",
    "in_no_dimensions": "The archive had no Nether or End; the server makes them anew.",
    "in_no_mods": "The archive had no mods' data.",
    "in_settings_applied": (
        "The old server's settings (server.properties) apply where our server's own do not set" " them."
    ),
    "in_no_settings": "The archive had no server.properties; the world's game rules came along.",
    "in_gamerules_kept": "Our game rules were set on the imported world.",
    "in_not_started": (
        "The server has no modpack yet: the world is in place unchecked and starts with the first" " modpack."
    ),
    "in_player_written": "The world's own player (its owner's inventory and position) belongs to the account named.",
    "in_player_pending": "The account named is not known yet; the world's own player is given to it once it is.",
    "in_player_unassigned": "The world's own player was left out: no Minecraft name was given for it.",
    "in_gamerules_partial": "Some of our game rules could not be set on the imported world.",
    # The join page.
    "join_intro": (
        "Ask for a Minecraft (Java Edition) name to be let in on this server. A maintainer decides;"
        " once approved, the name can join at once."
    ),
    "for_me": "For me",
    "for_friend": "For a friend",
    "name_label": "Minecraft name",
    "note_label": "Who is your friend?",
    "note_hint": 'For the maintainers, e.g. "Kai\'s classmate Ben". At most {most} characters.',
    "name_hint": "Exactly as in Minecraft: 3 to 16 letters, digits or _",
    "who_for": "Who is it for?",
    "send": "Send the request",
    "your_requests": "Your requests",
    "mine_self": "for you, asked {date}",
    "mine_friend": "for a friend, asked {date}",
    "state_pending": "pending",
    "state_approved": "approved",
    "state_denied": "denied",
    "state_removed": "removed",
    "maint_intro": (
        "An approved name joins at once; Remove takes it off the whitelist again."
        " The server's own list is always let in."
    ),
    "waiting": "Waiting for a decision",
    "let_in": "Let in",
    "recent": "Denied or removed, last {days} days",
    "nobody_waiting": "Nobody is waiting.",
    "nobody_yet": "Nobody yet.",
    "none": "None.",
    "who_self": "asked by {user} for themselves",
    "who_friend": "asked by {user} for a friend",
    "account": "account {account}",
    "last": "{action} by {user}, {date}",
    "act_requested": "asked",
    "act_approve": "approved",
    "act_deny": "denied",
    "act_remove": "removed",
    "approve": "Approve",
    "deny": "Deny",
    "remove": "Remove",
    "remove_keep": "Keep {name}",
    "remove_what": "{name} can no longer join until someone asks again and a maintainer approves.",
    "remove_name": "Remove {name}",
    # Pages of errors.
    "forbidden": "This page is only for {group}.",
    "not_found": "There is no such page.",
    "unreadable": "Something this page needs cannot be read; tell a maintainer.",
    "maintainers_only": "This page is for the maintainers only.",
    "back": "Back",
    # The messages after a form (?m=).
    "m_requested": "Thank you: the maintainers have been told and will decide soon.",
    "m_decided": "Saved.",
    "m_uploaded": "Uploaded. The server switches to it in a few minutes.",
    "m_deleted": "Deleted.",
    "m_name": "That is no Minecraft name: 3 to 16 letters, digits or _.",
    "m_taken": "That name is already asked for or let in.",
    "m_own": "You have a request of your own waiting already.",
    "m_friends": "You have as many requests for friends waiting as you may.",
    "m_day": "That is enough requests for today; try again tomorrow.",
    "m_note": "The note is too long.",
    "m_token": "The form had run out; please send it again.",
    "m_unknown": "No such request.",
    "m_state": "That request cannot be changed that way.",
    "m_changed": "That request changed meanwhile; look at it again.",
    "m_full": "The list of requests is full; tell a maintainer.",
    "m_user": "Your account name cannot be used here; tell a maintainer.",
    "m_large": "The file is too large.",
    "m_space": "There is not enough space for the file; tell a maintainer.",
    "m_zip": "That is no modpack: the file is no .mrpack (zip) file.",
    "m_index": "That is no Minecraft modpack: modrinth.index.json is missing or wrong.",
    "m_traversal": "The modpack names a file outside of itself.",
    "m_exists": "A modpack of that name is there already; rename the file or delete the old one.",
    "m_filename": "The file's name: letters, digits, spaces, . _ + - and ending in .mrpack.",
    "m_busy": "Another upload is under way; try again when it is done.",
    "m_nofile": "Choose a .mrpack file first.",
    "m_missing": "There is no such modpack.",
    "m_current": "The server runs that modpack; it cannot be deleted.",
    "m_nocurrent": "Which modpack the server runs is not known yet; try again in a few minutes.",
    "m_broken": "The upload broke off; please try again.",
    "m_import_uploaded": "Uploaded. The server takes it within a few minutes; its state shows below.",
    "m_import_cancelled": "Cancelled, unless the server had just begun it; its state shows below.",
    "m_import_notqueued": "That import no longer waits; it cannot be cancelled.",
    "m_import_missing": "There is no such import.",
    "m_import_archive": "That is no .zip or .tar.gz archive, or not the kind its name says.",
    "m_import_filename": "The file's name: letters, digits, spaces, . _ + - ( ) and ending in .zip, .tar.gz or .tgz.",
    "m_import_nofile": "Choose a .zip or .tar.gz file first.",
    "m_import_player": "That is no Minecraft name: 3 to 16 letters, digits or _.",
    "m_import_waiting": "Enough imports are waiting already; try again when they are done.",
    # The server page.
    "nav_server": "Server",
    "nav_backups": "Backups",
    "server_title": "The server",
    "server_state_online": "online",
    "server_state_starting": "starting",
    "server_state_sleeping": "sleeping",
    "server_state_stopped": "stopped",
    "server_state_failed": "failed",
    "server_state_busy": "being changed",
    "server_state_unknown": "not known",
    "server_is_online": "The server runs: join it from Minecraft with the address above.",
    "server_is_starting": "The server is starting; it takes a minute or two. This page shows when it is online.",
    "server_is_sleeping": "The server sleeps, as nobody was playing. Wake it up and it is ready in a minute or two.",
    "server_is_stopped": "The server is stopped. Start it below; it takes a minute or two.",
    "server_is_failed": (
        "The server does not run as it should. Try starting it; if that does not help, tell a" " maintainer."
    ),
    "server_is_busy": "The server is being switched, backed up or restored; it comes back by itself.",
    "server_is_unknown": "The server's state is not known yet; look again in a minute.",
    "server_players": "{online} of {most} players online",
    "server_version": "Minecraft {version}",
    "server_pack": "Modpack: {pack}",
    "server_sleeps": "It goes to sleep after {minutes} minutes without players.",
    "server_updated": "As of {date}.",
    "server_updated_old": "As of {date}: the state has not been updated since; tell a maintainer if that stays so.",
    "server_start": "Start the server",
    "server_start_sleeping": "Wake the server up",
    "server_start_failed": "Try to start it",
    "status_eyebrow": "Server status",
    "state_word_online": "Online",
    "state_word_starting": "Starting",
    "state_word_sleeping": "Sleeping",
    "state_word_stopped": "Stopped",
    "state_word_failed": "Not running right",
    "state_word_busy": "Being changed",
    "state_word_unknown": "Not known yet",
    "players_online": "Players online",
    "operator": "operator",
    "fact_version": "Minecraft",
    "fact_pack": "Modpack",
    "fact_sleeps": "Sleeps after",
    "fact_sleeps_value": "{minutes} minutes without players",
    "fact_owner": "Owner",
    "fact_no_owner": "none: any maintainer",
    "fact_managers": "Managers",
    "address": "Address",
    "play_heading": "Play on it",
    "play_hint": "Tap the address once to select it, then copy it into Minecraft under Multiplayer, Add Server.",
    "play_list": "Your name is on the list?",
    "play_list_text": "If not yet, ask on the {join} page.",
    "play_pack": "Same mods as the server",
    "play_pack_text": "Get the {pack} and import it in the Modrinth App.",
    "play_pack_link": "modpack",
    "zone": "For the maintainers",
    "controls_heading": "Server controls",
    "server_restart_what": "Everyone online is disconnected for about a minute, then can join again.",
    "server_stop_what": "The server stops until someone starts it again.",
    "keep_running": "Keep it running",
    "online_now": "Online now",
    "player_ban_keep": "Do not ban",
    "player_ban_what": "{name} is kicked and cannot join until the ban is lifted.",
    "player_ban_name": "Ban {name}",
    "player_ban_typed_what": "The name is kicked if it plays and cannot join until the ban is lifted.",
    "player_name_hint": "3 to 16 letters, digits or _",
    "server_restart": "Restart",
    "server_restart_confirm": "Restart the server now",
    "server_stop": "Stop",
    "server_stop_confirm": "Stop the server now",
    "server_stop_hint": (
        "The players online are told in the game first and the world is saved; the players let in on it"
        " can start a stopped server again."
    ),
    "requests_heading": "Recent actions",
    "no_requests": "Nothing yet.",
    "request_meta": "by {user}, {date}",
    "request_state_queued": "waiting",
    "request_state_running": "running",
    "request_state_done": "done",
    "request_state_failed": "failed",
    "action_start": "Start",
    "action_stop": "Stop",
    "action_restart": "Restart",
    "action_backup": "Backup",
    "action_restore": "Restore",
    "action_op": "Operator rights given",
    "action_deop": "Operator rights taken",
    "action_kick": "Kick",
    "action_ban": "Ban",
    "action_pardon": "Ban lifted",
    "action_settings": "Settings",
    # The host's messages on a request (its status file).
    "ctl_waiting": "Waiting for the server to take it.",
    "ctl_running": "Under way.",
    "ctl_done": "Done.",
    "ctl_next_start": "Saved; it applies at the server's next start.",
    "ctl_already_running": "The server runs already.",
    "ctl_not_running": "The server does not run; start it first.",
    "ctl_rate_limited": "The server was started often lately; try again later.",
    "ctl_no_pack": "The server has no modpack yet: it cannot start.",
    "ctl_start_failed": "The server did not start as it should; tell a maintainer.",
    "ctl_stop_failed": "The server could not be stopped; tell an administrator.",
    "ctl_unknown_backup": "There is no such backup.",
    "ctl_bad_backup": "That backup cannot be restored: it is no world the server can take.",
    "ctl_too_new": "That backup's world is of a newer Minecraft than the modpack's; switch the modpack first.",
    "ctl_no_space": "There is not enough space on the server's disk; tell an administrator.",
    "ctl_unhealthy": "The server did not start with that backup; the world before is back.",
    "ctl_rollback_failed": (
        "The restore failed and the world before did not come back by itself; tell an administrator" " now."
    ),
    "ctl_locked": "The administrator sets that in the server's configuration; it stays as it is.",
    "ctl_inventory_op": "The administrator gives that player operator rights; they stay.",
    "ctl_bad_request": "The request could not be read; send it again.",
    "ctl_error": "It failed; tell an administrator.",
    # The players and the settings (maintainers).
    "players_heading": "Players",
    "players_hint": (
        "Who may join at all is decided on the Join page. Operators may use the game's commands; a ban keeps"
        " a player out until it is lifted."
    ),
    "nobody_online": "Nobody is online.",
    "player_kick": "Kick",
    "player_op": "Make operator",
    "player_deop": "Take operator rights",
    "player_ban": "Ban",
    "player_ban_confirm": "Ban this player",
    "player_pardon": "Lift the ban",
    "ops_heading": "Operators",
    "op_inventory": "set by the administrator",
    "bans_heading": "Banned",
    "nobody_banned": "Nobody is banned.",
    "settings_heading": "Settings",
    "settings_hint": (
        "The difficulty and the default game mode apply at once; the others at the server's next restart."
        " What the administrator sets cannot be changed here."
    ),
    "settings_pending": "Changed settings apply at the next restart",
    "setting_difficulty": "Difficulty",
    "setting_gamemode": "Default game mode",
    "setting_pvp": "Players can hurt each other (PvP)",
    "setting_view_distance": "View distance (chunks)",
    "setting_simulation_distance": "Simulation distance (chunks)",
    "setting_max_players": "Most players at once",
    "setting_unknown": "(not known)",
    "setting_locked": "Set by the administrator.",
    "setting_now": "Applies at once.",
    "setting_next_start": "Applies at the next restart.",
    "value_peaceful": "peaceful",
    "value_easy": "easy",
    "value_normal": "normal",
    "value_hard": "hard",
    "value_survival": "survival",
    "value_creative": "creative",
    "value_adventure": "adventure",
    "value_true": "yes",
    "value_false": "no",
    "settings_button": "Save the settings",
    # The backups page (maintainers).
    "backups_title": "World backups",
    "backups_intro": (
        "The world is backed up before every modpack switch, import and restore, and whenever you back it up"
        " here. A restore backs the world as it is up first, then puts the backup in place and starts the"
        " server; if it does not start, the world before comes back. The modpack stays the one the server runs."
    ),
    "backup_now": "Back up now",
    "backups_heading": "Backups",
    "no_backups": "No backup yet.",
    "backup_reason_pack": "before a modpack switch",
    "backup_reason_import": "before an import",
    "backup_reason_restore": "before a restore",
    "backup_reason_manual": "backed up by hand",
    "backup_reason_replaced": "the world a restore by an administrator replaced",
    "backup_reason_other": "other",
    "backup_restore": "Restore",
    "backup_restore_confirm": "Replace the world with this backup",
    "backup_restore_keep": "Do not restore",
    "backup_restore_what": "The world goes back to {date}.",
    "backup_restore_safe": "Everything built since is in the backup made first, so it can come back.",
    "backup_restore_players": "Players online are disconnected for a few minutes.",
    "backups_safe": "A restore never loses the world as it is: it is backed up first and shows in this list.",
    # The messages after a control form.
    "m_start_asked": "The server starts within a minute or two; this page shows when it is online.",
    "m_stop_asked": "The server stops shortly, after telling the players.",
    "m_restart_asked": "The server restarts shortly, after telling the players.",
    "m_settings_asked": "Sent; the recent actions show when it is done.",
    "m_player_asked": "Sent; the recent actions show when it is done.",
    "m_backup_asked": "The world is backed up within a minute or two; the backup then shows below.",
    "m_restore_asked": "The restore begins shortly; the server page shows how it went.",
    "m_server_running": "The server runs already, or is being changed.",
    "m_start_waiting": "A start is under way already.",
    "m_start_limit": "You have started the server often enough this hour; try again later.",
    "m_control_waiting": "Enough actions are waiting already; try again in a few minutes.",
    "m_settings_invalid": "A setting had a value it cannot take.",
    "m_settings_none": "Nothing to change.",
    "m_player_action": "No such action.",
    "m_player_name": "That is no Minecraft name: 3 to 16 letters, digits or _.",
    "m_server_unknown": "There is no such server.",
    "m_backup_missing": "There is no such backup.",
    # Several servers (the host's servers-status): the servers page, the header, the roles.
    "nav_servers": "Servers",
    "servers_title": "Minecraft servers",
    "servers_intro": (
        "Every server for {group}, with its address for the Minecraft client. Open one to see who plays,"
        " start it, ask to join or get its modpack."
    ),
    "no_servers": "There is no server yet.",
    "server_open": "Open",
    "server_owner": "Owner: {owner}",
    "server_no_owner": "No owner: any maintainer",
    "server_managers": "Managers: {managers}",
    "role_owner": "you own it",
    "role_maintainer": "you are a maintainer",
    "role_manager": "you manage it",
    "role_player": "you play",
    # The public front page (no person: nothing about people).
    "sign_in": "Sign in",
    "front_intro": (
        "Our own Minecraft servers for {group}. Ask to be let in once, then play together whenever you" " like."
    ),
    "front_sign_in_hint": (
        "Signing in is for {group}. Everyone else: ask someone who can sign in to put your name on the" " list."
    ),
    "front_servers": "Servers",
    "nobody_playing": "Nobody is playing.",
    "front_nobody": "Nobody is playing. Signed in, you can wake it up.",
    "how_heading": "How to join",
    "how_get": "Get Minecraft and the Modrinth App",
    "how_get_text": (
        "Minecraft: Java Edition on a computer, and the free Modrinth App to play with the server's mods."
    ),
    "how_ask": "Sign in and ask for your name",
    "how_ask_text": (
        "On a server's Join page, ask for your Minecraft name to be let in. A maintainer says yes, usually the"
        " same day."
    ),
    "how_play": "Get the modpack and play",
    "how_play_text": (
        "Download the server's modpack (its button above, no sign-in needed; you can do it before you are let"
        " in), import it in the Modrinth App, add the server's address under Multiplayer and join."
    ),
    "front_pack": "Download the modpack",
    "too_many": "Too many requests; try again in a minute.",
    "switch_label": "Server",
    "switch_button": "Go",
    "registry_state_creating": "being made",
    "registry_state_deleting": "being deleted",
    "registry_state_failed": "failed",
    "server_registry_creating": "This server is being made; its pages work once it is ready.",
    "server_registry_deleting": "This server is being deleted: nothing can be changed on it any more.",
    "server_registry_failed": (
        "Something went wrong with this server; a maintainer has been told. Nothing can be changed for now."
    ),
    "read_only_notice": (
        "The portal is read-only for now (maintenance, or the servers' state is not current): you can look"
        " and download, changes wait."
    ),
    "server_other_running": "{title} runs now; one server runs at a time.",
    "server_start_whitelist": "Only the names let in may start the server: ask on its {join} page.",
    "update_pending": "The portal waits for an update that matches the servers' new state; try again in a few minutes.",
    "managers_only": "This page is for the server's managers and the maintainers only.",
    "backup_reason_final": "the last before a deletion",
    "m_read_only": "The portal is read-only for now: nothing was changed.",
    "m_stale_instance": (
        "This server was deleted and made again since the page was shown: nothing was changed. Look again."
    ),
    "m_server_unavailable": "Nothing can be changed on this server now (it is being made or deleted).",
    "m_start_whitelist": "Only the players on this server's whitelist start it: sign up first.",
    "m_backup_final": "Only the maintainers restore the last backup before a deletion.",
    "ctl_other_running": "Another server runs; one runs at a time.",
    "ctl_replace_refused": "The other server could not be stopped for this one.",
    "ctl_waiting_slot": "Waiting until no other server runs.",
    "ctl_not_routed": "The server started but cannot be reached yet; tell a maintainer.",
    "ctl_stale_instance": "The request was for a server deleted since.",
    "ctl_not_allowed": "The person who asked may not do this on this server.",
    # Self-service (the servers mode): the start while another server runs, a new server, the
    # deleted ones, a server's access page, the lifecycle requests.
    "nav_access": "Access",
    "other_players": "Players on it now: {count}.",
    "replace_button": "Stop {title} and start this one",
    "replace_keep": "Keep it running",
    "replace_what": "{title} is saved and stops (anyone on it is told first), then this server starts.",
    "replace_confirm": "Stop {title} and start this one",
    "replace_wait_at": (
        "It goes to sleep after {minutes} minutes without players, at about {at}; start this one then."
    ),
    "replace_wait": "It goes to sleep after {minutes} minutes without players; start this one then.",
    "replace_wait_later": "It goes to sleep once nobody plays on it; start this one then.",
    "new_link": "New server",
    "deleted_link": "Deleted servers ({count})",
    "changes_heading": "Servers made, deleted and changed",
    "no_changes": "Nothing asked for yet.",
    "lifecycle_create": "Make {server}",
    "lifecycle_delete": "Delete {server}",
    "lifecycle_undelete": "Bring {server} back",
    "lifecycle_grant": "Give the management of {server}",
    "lifecycle_revoke": "Take the management of {server} back",
    "lifecycle_transfer": "Hand {server} over",
    "lifecycle_tier": "Change the memory of {server}",
    "lifecycle_title": "Rename {server}",
    "srv_waiting": "Waiting.",
    "srv_running": "Under way.",
    "srv_done": "Done.",
    "srv_bad_request": "The request was not as it should be.",
    "srv_bad_version": "The host waits for an update of the portal.",
    "srv_stale_instance": "The request was for a server deleted since.",
    "srv_replayed": "The request had been sent before.",
    "srv_name_taken": "That name is taken.",
    "srv_name_reserved": "That name is reserved.",
    "srv_limit_existing": "There are as many servers as there may be.",
    "srv_limit_grace": "Two deleted servers wait already; it waits until one is gone.",
    "srv_no_space": "There is not enough disk space.",
    "srv_panel_failed": "The server could not be set up; nothing was kept.",
    "srv_isolation_failed": "The server's network was not as safe as it must be; nothing was kept.",
    "srv_rolled_back": "It went wrong and was undone.",
    "srv_not_found": "There is no such server.",
    "srv_grace_over": "Its grace period is over.",
    "srv_not_allowed": "Not allowed: the host does not do this for this server, or not for the person who asked.",
    "srv_busy": "The server was busy; try again in a few minutes.",
    "srv_error": "Something went wrong; a maintainer has been told.",
    "new_title": "A new server",
    "new_intro": (
        "A server of its own: its own world, whitelist, modpack, backups and settings. Players reach it at"
        " <name>.minecraft…; one server runs at a time, and each sleeps when nobody plays."
    ),
    "new_count": "{existing} of at most {most} servers exist.",
    "new_closed_limit_existing": "There are as many servers as there may be: delete one first.",
    "new_closed_no_space": "The disk has not enough room for another server now; tell the administrator.",
    "new_name_label": "Name",
    "new_name_hint": (
        "Its address and the way it is named everywhere, for good: 3 to 20 lower-case letters, digits and -,"
        " starting with a letter, not ending in - and no --."
    ),
    "new_title_label": "Title",
    "title_hint": "What the pages and Minecraft's server list show: 1 to 40 letters, digits, spaces and .,!?'()+&:-",
    "tier_label": "Memory",
    "tier_hint": "Small suits a few players and light modpacks; medium more.",
    "pack_from_label": "Start with the modpack of",
    "pack_from_hint": "Optional: the new server gets a copy of that server's modpack; else upload one later.",
    "pack_from_none": "none (upload one later)",
    "new_button": "Make the server",
    "reserved_heading": "Names that cannot be taken",
    "deleted_title": "Deleted servers",
    "deleted_intro": (
        "A deleted server waits {days} days with its world and backups, then it is gone for good. Until then a"
        " maintainer can bring it back, as long as no other server has its name."
    ),
    "deleted_meta": "deleted {deleted}, gone for good after {purge}",
    "deleted_taken": "Another server has its name now.",
    "undelete_button": "Bring it back",
    "deleted_none": "No deleted server is waiting.",
    "access_title": "Access",
    "access_intro": (
        "Who owns and manages this server. Its managers start and stop it, change its settings and players,"
        " decide on sign-ups and restore backups; packs and imports stay with the maintainers."
    ),
    "grant_stale": "no longer counts (no longer in the {group} group)",
    "revoke_button": "Take back",
    "no_managers": "Nobody manages it besides the maintainers.",
    "grant_label": "Give its management to",
    "grant_hint": "Someone in the {group} group.",
    "grant_button": "Give",
    "grant_nobody": "Everybody in the {group} group manages it already, or the group is not known yet.",
    "title_heading": "Title",
    "title_button": "Change the title",
    "tier_heading": "Memory",
    "tier_change_hint": "It applies at the server's next start.",
    "tier_button": "Change the memory",
    "transfer_heading": "Owner",
    "transfer_label": "Hand it over to",
    "transfer_hint": "Another maintainer becomes its owner.",
    "transfer_button": "Hand over",
    "transfer_nobody": "There is no other maintainer to hand it over to.",
    "delete_server_heading": "Delete the server",
    "delete_server_what": (
        "The server stops, its world gets a last backup, and its address goes. Everything is kept for {days} days:"
        " until then a maintainer can bring it back from the deleted servers."
    ),
    "delete_server_waits": "Two deleted servers wait already: the deletion waits until one of them is gone.",
    "delete_server": "Delete",
    "delete_confirm_label": "Type its name, {server}, to confirm",
    "delete_server_confirm": "Delete the server",
    "m_create_asked": (
        "New server requested; the host checks it, then makes the server within a few minutes (it shows below as"
        " being made until it is ready)."
    ),
    "m_delete_asked": (
        "Deletion requested; the host checks it and deletes the server within a minute (then it can be brought"
        " back for a while from the deleted servers)."
    ),
    "m_undelete_asked": "Undeletion requested; the host checks it and brings the server back within a few minutes.",
    "m_grant_asked": "Sent; the list below shows when it is done.",
    "m_revoke_asked": "Sent; the list below shows when it is done.",
    "m_transfer_asked": "Sent; the list below shows when it is done.",
    "m_tier_asked": "Sent; once the host has changed it, it applies at the server's next start.",
    "m_host_managed": "The host manages this server itself: it is not deleted, nor its memory changed, from here.",
    "host_managed_note": (
        "The host manages this server itself (its own configuration): it cannot be deleted, nor its memory"
        " changed, from here."
    ),
    "outcome_unseen": "The host has not taken the request yet; reload this page in a moment for its answer.",
    "outcome_queued": "The request waits for the host; reload this page in a moment for its answer.",
    "outcome_running": "The host is doing it now.",
    "outcome_done": "The host has done it.",
    "outcome_failed": "The host did not do it. {reason}",
    "m_title_asked": "Sent; the new title shows when it is done.",
    "m_replace_asked": "The other server stops, then this one starts; this page shows when it is online.",
    "m_name_invalid": (
        "That name cannot be used: 3 to 20 lower-case letters, digits and -, a letter first, no - last and no --."
    ),
    "m_name_reserved": "That name is reserved; choose another.",
    "m_name_taken": "A server has that name already, or a deleted one still holds it.",
    "m_title_invalid": "That title cannot be used: 1 to 40 letters, digits, spaces and .,!?'()+&:-",
    "m_tier_invalid": "That memory size cannot be chosen.",
    "m_pack_from_invalid": "That server's modpack cannot be copied.",
    "m_limit_existing": "There are as many servers as there may be.",
    "m_no_space": "The disk has not enough room for another server now.",
    "m_confirm_mismatch": "The name typed was not the server's: nothing was deleted.",
    "m_person_unknown": "That person cannot be chosen here.",
    "m_same_tier": "The server has that memory already.",
    "m_same_title": "The server has that title already.",
    "m_not_deleted": "That server is not waiting among the deleted ones.",
    "m_grace_over": "That server's grace period is over.",
    "m_servers_waiting": "Enough changes are waiting already; try again in a few minutes.",
    "m_request_waiting": "That is asked for already.",
    "m_other_running": "Another server runs now: look again before starting this one.",
    "m_replace_refused": "You may not stop the other server yet; it goes to sleep once nobody plays on it.",
    # The profile page: the person's own Minecraft names.
    "profile_link": "Profile",
    "profile_title": "Your profile",
    "profile_intro": "Who the portal takes you for, from your sign-in.",
    "profile_name": "Name",
    "profile_account": "Account",
    "profile_email": "Mail address",
    "profile_role": "On the portal",
    "profile_role_admin": "a maintainer of every server",
    "profile_role_player": "one of the {group}",
    "profile_names_heading": "Your Minecraft names",
    "profile_names_intro": (
        "The Java accounts you play with. The Join page offers the first one; where you asked for one of them"
        " and it was let in, you may start that server while it sleeps. Naming an account here lets nobody in."
    ),
    "profile_names_host": "Your names come from the portal's own list of people; a maintainer changes them.",
    "profile_names_none": "No Minecraft name yet.",
    "profile_names_off": "This portal does not keep Minecraft names on profiles.",
    "profile_names_label": "Minecraft names",
    "profile_names_hint": "Up to {most}, separated by commas or spaces; leave it empty to remove them.",
    "profile_names_checked": "Each new name is looked up at Mojang first.",
    "profile_save": "Save",
    "m_profile_saved": "Your Minecraft names are saved.",
    "m_profile_name": "That is no Minecraft name: 3 to 16 letters, digits and _.",
    "m_profile_many": "That is more names than a profile may hold.",
    "m_profile_taken": "Another person has that Minecraft name already, or it is reserved.",
    "m_profile_unknown": "Mojang knows no Minecraft account of that name.",
    "m_profile_check_failed": "The name could not be looked up at Mojang just now; please try again later.",
    "m_profile_host": "Your names come from the portal's own list of people: nothing was changed.",
    "m_profile_off": "This portal does not keep Minecraft names on profiles.",
    "m_profile_rate": "That is enough names looked up for an hour; please try again later.",
    "m_profile_full": "The profiles are full: nothing was changed; tell a maintainer.",
    # The portal's own sign-in (AUTH_MODE=oidc).
    "signin_failed": "The sign-in did not work. Please try again from the front page.",
}
