"""The pages' words (the portal speaks English)."""

# pylint: disable=too-many-lines  # one table of every text

from __future__ import annotations

# Each text by its key; {name}-style fields are filled in escaped (ui.Words). {group} is the word for
# FAMILY_GROUP's people (GROUP_NOUN, plural or collective): it stands where no article or verb
# form depends on it, and never at a sentence's start. Buttons and headings are in sentence case
# ("Lift the ban"), badges in lower case ("online", "pending"). "Next start" is when a change a
# server takes at its start applies (never "next restart": a stop and a start apply it too).
TEXTS: dict[str, str] = {
    # The header, the footer and the pages' titles.
    "signed_in_as": "Signed in as {name}",
    "sign_out": "Sign out",
    "nav_pack": "Modpack",
    "nav_join": "Join",
    "nav_import": "Import",
    "nav_mods": "Mods",
    "nav_log": "Log",
    "nav_files": "Files",
    # The phone's button that opens the pages' links.
    "nav_menu": "Menu",
    "files_title": "Files",
    "files_intro": (
        "The server's configuration files and data packs, as the server keeps them (copied a few times a"
        " minute). Text files up to 64 KB can be changed here; the server checks each change again and uses it"
        " at its next start. Mods, code and files with secrets are never shown."
    ),
    "files_none": "The server has not listed its files yet.",
    "files_updated": "Listed {when}.",
    "files_count": "{count} files",
    "files_count_one": "1 file",
    "files_open_all": "Open all folders",
    "files_close_all": "Close all folders",
    "file_binary": "Not text, or too big to show here.",
    "file_unreadable": "This file changed since it was listed; reload the page in a minute.",
    "file_edit_label": "Content",
    "file_save": "Save the change",
    "file_save_hint": "Saved as a new version: the server keeps the one before, and uses the change at its next start.",
    "files_back": "Back to the files",
    "pack_title": "Modpack",
    "join_title": "Join the Minecraft server",
    # The pack page.
    "pack_intro": (
        "The server runs the modpack below. Download it and import it in the Modrinth App (Add an instance,"
        " then Import or From file) to play with the same mods."
    ),
    "current_heading": "The server runs",
    "no_current": "The server has no modpack yet.",
    "vanilla_current": (
        "The server runs Vanilla (Fabric) {version}, without a modpack: Fabric with only the essentials. Vanilla"
        " clients can join, and you can add Fabric mods."
    ),
    "vanilla_next_hint": "The server switches to Vanilla (Fabric), without a modpack, after a backup of the world.",
    "paper_next_hint": "The server switches to Paper, without a modpack, after a backup of the world.",
    "purpur_next_hint": "The server switches to Purpur, without a modpack, after a backup of the world.",
    "paper_current": (
        "The server runs Paper {version}, without a modpack: a normal Minecraft Java client joins it. Paper takes"
        " plugins, not mods: find and add them on the Mods page."
    ),
    "purpur_current": (
        "The server runs Purpur {version}, without a modpack: a normal Minecraft Java client joins it. Purpur"
        " takes plugins, not mods: find and add them on the Mods page."
    ),
    "plain_upload_hint": "An upload switches the server to that modpack (Fabric) after a backup of the world.",
    "unknown_current": "Which modpack the server runs is not known yet.",
    "vanilla_heading": "Run without a modpack",
    "vanilla_intro": (
        "Vanilla (Fabric) is Fabric with only the essentials: vanilla clients can join, and you can add Fabric"
        " mods. Paper and Purpur are faster servers for plugins (where the server offers them). A normal"
        " Minecraft Java client joins each. The server switches after a backup of the"
        " world; an upload after this choice runs the modpack again. Choosing a newer version here updates it."
    ),
    "vanilla_version_label": "Software and Minecraft version",
    "vanilla_help": (
        "Vanilla (Fabric): Fabric with only the essentials. Vanilla clients can join, and you can add Fabric mods."
    ),
    "switch_confirm_label": "Type the server's name to confirm: {name}",
    "vanilla_newest": "the newest the server supports",
    "vanilla_button": "Switch",
    "vanilla_clear_hint": (
        "A software is chosen instead of a modpack. Taking it back runs the newest uploaded modpack again."
    ),
    "vanilla_clear_button": "Back to the newest modpack",
    "world_version_hint": (
        "The world was last saved by Minecraft {version}. Minecraft cannot go back: an older version would"
        " break the world, so it cannot be chosen. To go back, an administrator restores a backup made before"
        " the switch."
    ),
    "version_older_than_world": "(older than the world)",
    "vanilla_none_for_world": "Every version offered is older than the world: none can be chosen.",
    "software_choice": "{software} {version}",
    "build_version": "(build {version})",
    "fact_world": "World",
    "fact_world_value": "last saved by Minecraft {version}",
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
        "A Fabric modpack (.mrpack) exported from the Modrinth App, at most {size}; other loaders do not run"
        " here. The newest upload becomes the server's modpack a few minutes later; the world is backed up"
        " first."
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
    # An operation under way (progress.html): the host's stage, else what is known of it.
    "op_waiting": "Waiting for the server to take it.",
    "op_running": "Under way.",
    "op_starting": "Starting.",
    "op_busy": "Being changed.",
    "op_creating": "Being set up.",
    "op_deleting": "Being deleted.",
    "op_elapsed": "for {time}",
    "op_sent": "Sent: waiting for the server to take it.",
    "op_sent_behind": "Sent: it waits until the job under way has ended.",
    "op_sent_late": "Sent at {time} and not taken yet: the server may be busy with a long job; it takes it after that.",
    "op_step": "Step {step} of {steps}: {stage}",
    "op_eta": "About {time} left.",
    "op_eta_soon": "Almost done.",
    "op_countdown": "{seconds} s left.",
    "op_stale": (
        "No news from the server since {time}. It may still be working: if nothing changes, ask a"
        " maintainer to look at the server's log."
    ),
    # A failure's finer cause (the host's result's detail; progress.DETAILS) and what to do.
    "result_detail_oom": (
        "It ran out of memory: choose a bigger memory tier on the server's Access page, or use fewer or lighter"
        " mods."
    ),
    "result_detail_java_version": (
        "A mod needs another Java version than the server has: remove it, or choose a version of it made for this"
        " Minecraft version."
    ),
    "result_detail_missing_dependency": "A mod needs another mod that is missing: add that one, or remove the mod.",
    "result_detail_missing_dependency_mod": (
        "A mod dependency is missing ({mod}: the missing mod, or the one that needs it): add what is missing"
        " (a mod's Modrinth page names what it needs), or remove the mod that needs it."
    ),
    "result_detail_incompatible_mod": (
        "Some mods do not work together or with this Minecraft version: remove the one added last, or choose"
        " versions that fit."
    ),
    "result_detail_incompatible_mod_mod": (
        "The mod {mod} does not work with this Minecraft version or with another mod: remove it, or choose a"
        " version of it that fits."
    ),
    # How an operation ended badly (the host's result; progress.REASONS), until dismissed.
    "result_kind_pack": "The modpack switch",
    "result_kind_start": "The start",
    "result_kind_restart": "The restart",
    "result_kind_backup": "The backup",
    "result_kind_restore": "The restore",
    "result_kind_mods": "Applying the mods",
    "result_kind_import": "The world import",
    "result_failed": "{kind} failed.",
    "result_failed_in": "{kind} failed at: {stage}.",
    "result_reason_version_mismatch": "The modpack is made for another Minecraft version than the server's.",
    "result_reason_loader_mismatch": "The modpack needs another mod loader than the server's.",
    "result_reason_download_failed": "A file of the modpack or a mod could not be downloaded.",
    "result_reason_unhealthy": "The server did not become ready with it.",
    "result_reason_backup_failed": "The world could not be backed up first, so nothing was changed.",
    "result_reason_copy_failed": "The modpack could not be put in place.",
    "result_reason_no_space": "The server's disk is full.",
    "result_reason_stop_failed": "The server could not be stopped.",
    "result_reason_timeout": "It took too long and was stopped.",
    "result_reason_error": "Something went wrong on the server.",
    "result_rolled_back": "The server went back to {pack}.",
    "result_kind_crash": "The server",
    "result_crashed": "The server stopped by itself: it crashed.",
    "result_detail_downgrade": (
        "The world was last played on a newer Minecraft than this one, and Minecraft cannot load a world"
        " backwards: use a modpack (or vanilla) for the world's version or newer. Going back to an older"
        " version means restoring the backup made before the update."
    ),
    "result_detail_bad_choice": "The choice of software could not be read: choose it again on the modpack page.",
    "result_detail_unsupported_version": (
        "This Minecraft version is not supported here yet (the proxy players connect through does not know it):"
        " choose a modpack for a supported version."
    ),
    "result_detail_port_in_use": (
        "Another program holds the server's port: a maintainer has to free it, then start again."
    ),
    "result_detail_world_corrupt": (
        "The world's files are damaged: the server's owner or a maintainer can restore a backup on the Backups page."
    ),
    "result_detail_mod_crash": "A mod crashed the server: remove or update the mod added or updated last.",
    "result_detail_mod_crash_mod": "The mod {mod} crashed the server: remove it, or choose another version of it.",
    "result_detail_watchdog": (
        "The server hung (one game tick took more than a minute) and was stopped: often a large farm, very many"
        " animals or items, or a mod. Start it again and look at what was built or added last."
    ),
    # What to do about a failure without a finer cause, by its reason (progress.REASONS).
    "result_todo_version_mismatch": (
        "Use a modpack made for the server's Minecraft version (the Modrinth App shows it for each profile)."
    ),
    "result_todo_loader_mismatch": (
        "Use a Fabric modpack that includes Fabric API: export it again from a Fabric profile in the Modrinth App."
    ),
    "result_todo_download_failed": (
        "Often a short outage at Modrinth: try again in a few minutes. If it keeps failing, a mod may be gone from"
        " Modrinth: update or remove it."
    ),
    "result_todo_unhealthy": (
        "Remove the mod added or changed last and start again; the server's log (below, for its managers) says" " more."
    ),
    "result_todo_backup_failed": "Nothing was changed. Ask a maintainer: the disk may be full or the world damaged.",
    "result_todo_copy_failed": "Upload the modpack again; if it fails again, ask a maintainer.",
    "result_todo_no_space": "Delete backups or modpacks no longer needed, or ask a maintainer for more room.",
    "result_todo_stop_failed": "Wait a few minutes and try again; if the server still runs, ask a maintainer.",
    "result_todo_timeout": (
        "A large modpack takes long on its first start: try once more. If it takes too long again, a bigger memory"
        " tier may help."
    ),
    "result_todo_error": "Try again in a few minutes; if it fails again, ask a maintainer to look at the server's log.",
    "result_todo_crash": (
        "Start it again. If it crashes again soon, remove the mod added or updated last; the server's log (below,"
        " for its managers) says more."
    ),
    # A failure's log lines (logs.py), for those who may read the server's log.
    "excerpt_log": "The server's log around it ({count} lines)",
    "excerpt_crash_report": "The crash report ({count} lines)",
    "excerpt_hint": (
        "Addresses, mail addresses and secrets are hidden. Errors are marked; the first error from the top is"
        " usually the cause."
    ),
    "result_what_now": (
        "Upload a fixed modpack, or delete the one that failed on the modpack page to go back; the"
        " maintainers find the details in the server's log."
    ),
    "pack_failed_marker": (
        "The modpack {name} did not start: the server is not ready with it. Delete it on the modpack"
        " page to go back to the one before."
    ),
    "failure_heading": "Something did not work",
    "failure_dismiss": "Dismiss",
    "running_failed": "{count} failed",
    "running_failed_one": "1 failed",
    "progress_unit_files": "{done} of {total} files.",
    "progress_unit_mods": "{done} of {total} mods.",
    "progress_unit_mb": "{done} of {total} MB.",
    "progress_unit_chunks": "{done} of {total} chunks.",
    # The header's list of what is under way (base.html), on every page of the signed-in.
    "running_summary": "{count} under way",
    "running_summary_one": "1 under way",
    "running_heading": "Under way",
    "running_import": "{server}: world import",
    "running_request": "Server {server}: change",
    "sending": "Sending…",
    "page_news": "This page has news.",
    "page_news_show": "Show",
    "page_signed_out": "Your sign-in has ended: this page no longer updates. Reload it to sign in again.",
    "running_hint": "These go on without this page: leave it, reload it or close it, and come back.",
    "stage_working": "Working on it",
    "stage_check": "Checking the archive",
    "stage_unpack": "Unpacking the world",
    "stage_backup": "Backing up the world",
    "stage_place": "Putting the world in place",
    "stage_start": "Starting the server with it",
    "stage_stopping": "Stopping the server",
    "stage_pack": "Setting up the modpack",
    "stage_install": "Downloading the modpack's files",
    "stage_mods": "Setting up the mods",
    "stage_container": "Starting the server's container",
    "stage_loading": "Minecraft is loading",
    "stage_spawn": "Preparing the spawn area",
    "stage_prepare": "Preparing",
    "stage_files": "Making the server's files",
    "stage_network": "Setting up its network",
    "stage_panel": "Setting up the server",
    "stage_proxy": "Making its address reachable",
    "stage_jobs": "Setting up its jobs",
    "stage_drain": "Letting the players leave",
    "stage_move": "Putting its files aside",
    "stage_remove": "Removing the server",
    "progress_message_downloading": "Downloading.",
    "progress_message_waiting_lock": "Waiting for another job to finish.",
    "progress_message_slow": "This takes longer than usual.",
    "upload_started": "Uploading…",
    "upload_percent": "Uploading: {percent} %",
    "upload_failed": "The upload did not go through. Try again.",
    "upload_paused": "Upload paused at {percent} %: it goes on by itself when the connection is back.",
    "upload_hashing": "Checking the file…",
    "upload_resume": (
        "An upload of {name} stopped at {percent} %. Choose the same file below and upload again: it"
        " goes on from there."
    ),
    "upload_resume_other": "That is not the same file: its upload starts anew (the unfinished one is discarded).",
    "upload_discard": "Discard it",
    "upload_unfinished_hint": (
        "An unfinished upload goes on in the browser that began it: choose the same file there again. One"
        " without news for a day is removed."
    ),
    "upload_new_tab": "While the upload runs, links open in a new tab, so this page and its upload stay.",
    "running_upload_packs": "{server}: modpack upload",
    "running_upload_import": "{server}: world upload",
    "running_uploading": "Uploading",
    "running_paused": "Paused: open its page and choose the file again to go on",
    "running_paused_summary": "{count} paused",
    "running_paused_summary_one": "1 paused",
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
    # The request form, folded for those who decide and once one has asked.
    "join_form_fold": "Ask for a name to be let in",
    "join_form_again": "Ask for another name",
    "send": "Send the request",
    "your_requests": "Your requests",
    "mine_self": "for you, asked {date}",
    "mine_friend": "for a friend, asked {date}",
    "mine_pending": "A maintainer decides soon; this page shows the decision when it comes (no need to reload).",
    "mine_approved": "Approved: the name may join now (the server's address is on its page).",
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
    "back": "Back to the servers",
    "back_front": "Back to the front page",
    # The messages after a form (?m=).
    "m_requested": "Thank you: the maintainers have been told and will decide soon.",
    "m_decided": "Saved.",
    "m_uploaded": "Uploaded. The server switches to it in a few minutes.",
    "m_deleted": "Deleted.",
    "m_name": "That is no Minecraft name: 3 to 16 letters, digits or _.",
    "m_taken": "That name is already asked for or let in.",
    "direct_heading": "Let a name in",
    "direct_intro": (
        "Adds a Minecraft name to the whitelist at once, without a sign-up; it shows below as let in by you."
    ),
    "direct_button": "Let this name in",
    "whitelist_heading": "On the server's whitelist now",
    "whitelist_hint": (
        'As the server\'s own whitelist says. Names marked "added on the server" came from its console or by'
        " hand, not through this page."
    ),
    "whitelist_elsewhere": "added on the server",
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
    "m_resume_ticket": "This upload cannot be continued here: start it again.",
    "m_resume_expired": "This upload was begun more than a day ago: start it again.",
    "m_resume_gone": "The part already uploaded is gone (unused for a day, or discarded): start again.",
    "m_resume_busy": "This upload is being continued elsewhere (another tab?).",
    "m_resume_chunk": "A part of the upload did not arrive right; try again.",
    "m_resume_mismatch": "The file is not the one this upload began with: nothing was kept.",
    "m_resume_limit": "Three uploads are unfinished here: finish or discard one first.",
    "m_resume_aborted": "The unfinished upload was discarded.",
    "m_upload_refused": "You may no longer upload here: nothing was kept.",
    "m_nofile": "Choose a .mrpack file first.",
    "m_missing": "There is no such modpack.",
    "m_fetch_asked": "Asked: the server fetches the modpack from Modrinth; it then shows here as an upload.",
    "m_fetch_off": "This server does not fetch modpacks from Modrinth.",
    "m_fetch_exists": "An upload of that name is already here; delete it first.",
    "m_file_asked": "Asked: the server writes the change and uses it at its next start.",
    "m_file_changed": "The file changed on the server since you opened it; open it again and redo the change.",
    "m_file_unknown": "That file is not one that may be changed here.",
    "m_file_invalid": "That is not text this page can save (at most 64 KB, no NUL).",
    "m_file_unchanged": "Nothing changed.",
    "m_files_off": "This server does not show its files.",
    "m_files_limit": "Too many changes this hour; wait a while.",
    "m_vanilla_chosen": "Chosen: the server switches after a backup of the world, within a few minutes.",
    "m_switch_confirm_mismatch": "The name typed was not the server's: nothing was switched.",
    "m_version_downgrade": "That version is older than the world: Minecraft cannot go back.",
    "m_vanilla_cleared": "Choice taken back: the server goes back to the newest modpack.",
    "m_vanilla_missing": "Nothing was chosen instead of a modpack.",
    "m_vanilla_bad": "That is no choice.",
    "m_version_not_offered": "That Minecraft version is not offered (any more).",
    "m_current": "The server runs that modpack; it cannot be deleted.",
    "m_nocurrent": "Which modpack the server runs is not known yet; try again in a few minutes.",
    "m_broken": "The upload broke off; please try again.",
    "m_import_uploaded": "Uploaded. The server takes it within a few minutes; its state shows below.",
    "m_import_cancelled": "Cancelled, unless the server had just begun it; its state shows below.",
    "m_mod_added": "Added. The server loads it at its next start.",
    "m_mod_removed": "Removed. The server drops it at its next start.",
    "m_mod_pinned": "Changed. The server takes that version at its next start.",
    "m_mod_present": "That mod is on the list already.",
    "m_mod_limit": "The list is full; remove a mod first.",
    "m_mod_unknown": "That mod is not on the list (any more).",
    "m_mod_invalid": "That change cannot be made.",
    "m_mod_stale": "That offer is too old or the server changed since; search again.",
    "m_mods_off": "This server takes no extra mods.",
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
    "server_is_starting": (
        "The server is starting: a minute or two without mods, several minutes with many, longer after a mod"
        " change (it downloads them first). This page shows each step and, when the server knows it, the time"
        " left."
    ),
    "server_is_sleeping": (
        "The server sleeps, as nobody was playing. Wake it up: it is ready in a minute or two, several minutes"
        " with many mods."
    ),
    "server_is_stopped": "The server is stopped. Start it below: a minute or two, several minutes with many mods.",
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
    "server_updated_old": "As of {date}: the state has not been updated since. If that stays so, tell a maintainer.",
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
    "sleeps_at": "Nobody is playing: it goes to sleep at {at} (in {minutes} min) unless someone joins.",
    "sleeps_awake": "Kept awake until {at}.",
    "keep_awake": "Keep it awake {minutes} more minutes",
    "woken_by": "Started by {user}, {date}.",
    "woken_by_join": "Started by {player} joining in Minecraft, {date}.",
    "wake_on_join_hint": (
        "Joining it in Minecraft wakes it up too, for players on its whitelist: the game says how long to wait,"
        " then join again."
    ),
    "request_meta_join": "by {player} joining in Minecraft, {date}",
    "action_keep_awake": "Kept awake",
    "ctl_awake_max": "It is kept awake for the longest time already (an hour from now).",
    "m_awake_asked": "Asked: the server stays awake longer. The time above changes in a moment.",
    "m_awake_not_online": "It can be kept awake only while it runs and its host says when it goes to sleep.",
    "m_awake_waiting": "Your last keep-awake is not done yet.",
    "m_awake_limit": "You have kept it awake often enough this hour; try again later.",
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
    # The mods pages (mods.html, mod.html) and the join page's list.
    "mods_title": "Mods",
    "mods_intro": (
        "The server loads these mods from Modrinth besides its modpack, for {loader} and Minecraft {version}."
        " Changes take effect at its next start."
    ),
    "loader_fabric": "Fabric",
    "loader_forge": "Forge",
    "loader_neoforge": "NeoForge",
    "loader_quilt": "Quilt",
    "loader_vanilla": "Vanilla (Fabric)",
    "loader_paper": "Paper",
    "loader_purpur": "Purpur",
    "loader_version": "(loader {version})",
    "vanilla_no_mods": "(only the essentials: vanilla clients can join, Fabric mods can be added)",
    "software_line": "Minecraft {version} · {loader}",
    "fact_software": "Software",
    # The log page (logs.py).
    "log_title": "Log",
    "log_intro": (
        "What the server writes while it runs, its last 500 lines, as the server shares them: addresses, mail"
        " addresses and secrets are hidden. Errors and warnings are marked; the first error from the top is"
        " usually the cause."
    ),
    "log_none": "The server shares no log yet: it comes once the server has started.",
    "log_running": "The server runs: {count} lines, the newest at the bottom, as of {date}; refreshed by itself.",
    "log_stopped": "The server does not run: its last run's {count} lines, as of {date}.",
    "log_no_problems": "No errors or warnings in these lines.",
    "log_all": "All lines",
    "log_problems": "Errors and warnings",
    "log_download": "Download as text",
    # The live console (console.py), on the log page.
    "console_heading": "Console",
    "log_heading": "The server's output",
    "console_intro_full": (
        "Send any command to the server's console, as an operator would in the game, without the slash. Every"
        " command is recorded with your name."
    ),
    "console_intro_manager": (
        "Send a command to the server's console, as an operator would in the game, without the slash. Every"
        " command is recorded with your name."
    ),
    "console_allowed": "As a manager you may send: {commands}.",
    "console_state_hint": (
        "The panel reads the server's state back: operators, bans and settings changed here show on the server"
        " page within a minute. The whitelist follows the approved sign-ups, so a name added here is dropped at"
        " the next whitelist run: approve a sign-up on the Join page instead."
    ),
    "console_not_running": "The server does not run: start it to send commands.",
    "console_label": "Command",
    "console_placeholder": "say Dinner in five minutes!",
    "console_send": "Send",
    "console_recent": "Sent lately",
    "console_none": "No command sent lately.",
    # The usage card (stats.py).
    "usage_heading": "Usage",
    "usage_not_running": "The server does not run: no usage to show.",
    "usage_none": "No numbers from the server yet; they come within a minute of its start.",
    "usage_cpu": "CPU",
    "usage_percent": "{percent} %",
    "usage_cpu_cores": "of {cores} cores",
    "usage_cpu_one": "of one core",
    "usage_memory": "Memory",
    "usage_memory_of": "of {limit} ({percent} %)",
    "usage_memory_limit": "limit {limit}",
    "usage_tps": "Ticks per second",
    "usage_tps_smooth": "smooth",
    "usage_tps_slow": "a little slow",
    "usage_tps_laggy": "laggy: the game runs slower than it should",
    "usage_tps_unknown": "not known (Minecraft 1.20.3 and later)",
    "usage_mspt": "{mspt} ms a tick",
    "usage_updated": "Measured {date}; refreshed by itself.",
    "mods_none": "No extra mods yet.",
    "mods_waiting": "The list changed since the server started; it takes the changes at its next start or restart.",
    "mods_applied": "The server runs this list.",
    "mods_failed": "The server could not install {title} at its last start.",
    "mod_client_required": "players need it too",
    "mod_client_optional": "players may add it",
    "mod_client_unsupported": "on the server only",
    "mod_client_unknown": "whether players need it is not known",
    "mod_pinned": "version {version}",
    "mod_pin_outdated": "(chosen for another Minecraft version: the newest that fits is used)",
    "mod_latest": "the newest version that fits",
    "mod_added_meta": "added by {user}, {date}",
    "mod_versions": "Versions",
    "mod_remove": "Remove",
    "mod_keep": "Keep it",
    "mod_remove_what": "{title} leaves the server at its next start; its data in the world may be lost.",
    "mod_remove_confirm": "Remove {title}",
    "mods_query": "Search Modrinth",
    "mods_search": "Search",
    "mods_found": "{count} {noun} fit this server.",
    "mods_popular": "The most downloaded of the {count} {noun} that fit this server.",
    "mods_no_hits": "Nothing fits this search.",
    "modpacks_title": "Modpacks on Modrinth",
    "modpacks_intro": (
        "Fabric modpacks from Modrinth's catalogue. Pick one and a version: the server fetches it and it"
        " becomes the newest upload here, checked as any other; the server switches to it a few minutes"
        " later, after a backup of the world."
    ),
    "modpacks_find": "Find a modpack on Modrinth",
    "modpacks_open": "Browse Modrinth's modpacks",
    "modpacks_found": "{count} Fabric modpacks run on a server.",
    "modpacks_popular": "The most downloaded of the {count} Fabric modpacks that run on a server.",
    "modpacks_back": "Back to the modpacks",
    "modpack_versions": "Versions with a file this server may fetch",
    "modpack_games": "Minecraft {versions}",
    "modpack_size": "{size}",
    "modpack_fetch": "Fetch this version",
    "modpack_fetch_keep": "Do not fetch",
    "modpack_fetch_what": (
        "{title} {version} becomes the newest upload: the server switches to it a few minutes later, after a"
        " backup of the world (the backups page can bring the world back)."
    ),
    "modpack_fetch_name": "Fetch {version} and switch",
    "modpack_no_versions": "No Fabric version of it can be fetched (none, or each too big).",
    "fetch_pending": "Fetching {title} {version} from Modrinth (asked by {user}).",
    "fetch_done": "{name} was fetched from Modrinth and is listed above.",
    "fetch_failed_too_big": "The modpack from Modrinth was too big for this server.",
    "fetch_failed_hash": "The file from Modrinth was not the one it named; nothing was kept.",
    "fetch_failed_download": "The modpack could not be fetched from Modrinth; try again later.",
    "fetch_failed_name": "The modpack's file name could not be used.",
    "fetch_failed_exists": "An upload of that name was already here; delete it first.",
    "fetch_failed_": "The modpack could not be fetched from Modrinth.",
    "kind_mod": "Mods",
    "kind_datapack": "Data packs",
    "kind_plugin": "Plugins",
    "kind_noun_mod": "mods",
    "kind_noun_datapack": "data packs",
    "kind_noun_plugin": "plugins",
    "kind_tag_datapack": "data pack",
    "kind_tag_plugin": "plugin",
    "mods_find_mod": "Find mods",
    "mods_find_datapack": "Find data packs",
    "mods_find_plugin": "Find plugins",
    "mods_kinds": "Show",
    "mod_open": "Add…",
    "mod_update": "Newer: {version}",
    "mod_update_hint": "A newer version than the one chosen fits the server; open its versions to use it.",
    "mod_dependencies": "What the newest version needs",
    "mod_dependencies_none": "It needs nothing else.",
    "mod_dependency_required": "comes with it (the server installs it too)",
    "mod_dependency_optional": "optional: add it as well if you want it",
    "mod_dependency_incompatible": "does not work with it",
    "mod_dependency_listed": "on the list",
    "mod_dependency_unnamed": "a project Modrinth did not name ({project})",
    "mod_incompatible_listed": "{title} is on the list and does not work with this one: remove one of them.",
    "mod_dependency_in_pack": "in the modpack",
    "mod_incompatible_in_pack": (
        "{title} comes with the server's modpack and does not work with this one: add it only with a"
        " modpack without {title}."
    ),
    "mod_in_pack": "It comes with the server's modpack already: the server loads it without adding it here.",
    "mods_searching": "Searching Modrinth…",
    "mods_show_results": "Show the most downloaded",
    "mods_search_failed": "Modrinth cannot be reached right now; try again in a minute.",
    "mods_search_limit": "Too many searches; wait a minute.",
    "pager_label": "Pages of {what}",
    "pager_search": "the results",
    "pager_versions": "the versions",
    "pager_previous": "Previous",
    "pager_next": "Next",
    "pager_page": "Page {number}",
    "filter_label": "Filter",
    "filter_count": "{shown} of {total} match",
    "filter_none": "Nothing matches the filter.",
    "mods_source": "Search results come from Modrinth (modrinth.com).",
    "mod_downloads": "{count} downloads",
    "mod_on_list": "on the list",
    "mod_add": "Add",
    "mod_on_modrinth": "on Modrinth",
    "mods_back": "Back to the mods",
    "mod_versions_heading": "Versions for {loader} and Minecraft {version}",
    "mod_unpin": "Always the newest that fits",
    "mod_add_latest": "Add the newest that fits",
    "mod_version_release": "release",
    "mod_version_beta": "beta",
    "mod_version_alpha": "alpha",
    "mod_pinned_here": "chosen",
    "mod_pin": "Use this version",
    "mod_add_version": "Add this version",
    "mod_no_versions": "No version of it fits this server.",
    "player_mods_heading": "Mods you need too",
    "player_mods_fold": "The mods",
    "player_mods_intro": "Besides the {pack}, the server runs these mods; add them to your game as well.",
    "zone": "Managing the server",
    "controls_heading": "Server controls",
    "server_restart_what": (
        "The players are warned first and have a little while to finish; then the world is saved, the server"
        " stops and starts again. Everyone online is disconnected meanwhile: a minute or two without mods,"
        " several minutes with many (longer after a mod change). This page shows each step."
    ),
    "server_stop_what": (
        "The players are warned first and have a little while to finish; then the world is saved and the server"
        " stops until someone starts it again."
    ),
    "restart_now": "Restart now to apply",
    "applies_at_wake": "It applies when the server wakes up or is started next.",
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
    "request_meta_by": "by {user}",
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
    "action_command": "Console command",
    # The host's messages on a request (its status file).
    "ctl_waiting": "Waiting for the server to take it.",
    "ctl_running": "Under way.",
    "ctl_done": "Done.",
    "ctl_next_start": "Saved; it applies at the server's next start.",
    "ctl_file_changed": "The file changed on the server since it was opened; nothing was written.",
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
    # The server page's faces past the first ten, its players card's typed-name part, the recent
    # requests past the first five.
    "players_more": "and {count} more",
    "players_more_link": "(all in the players card)",
    "player_typed_heading": "Someone not online",
    "requests_more": "{count} earlier",
    "players_heading": "Players",
    "players_hint": (
        "Who may join at all is decided on the Join page. Operators may use the game's commands; a ban keeps"
        " a player out until it is lifted."
    ),
    "nobody_online": "Nobody is online.",
    "player_kick": "Kick",
    "player_kick_keep": "Do not kick",
    "player_kick_what": "{name} is disconnected at once (whatever they are doing) and may join again.",
    "player_kick_name": "Kick {name}",
    "player_op": "Make operator",
    "player_deop": "Take operator rights",
    "player_ban": "Ban",
    "player_ban_confirm": "Ban this player",
    "player_pardon": "Lift the ban",
    "ops_heading": "Operators",
    "ops_hint": (
        "Operators use the game's commands in Minecraft itself (such as /gamemode or /tp). Running the server"
        " here (starting, stopping, its settings) is given on its Access page."
    ),
    "player_op_manager": "Make operator and manager",
    "op_why_unknown_once": (
        "Players nobody here is known to play as can be made operators only, not managers of the server."
    ),
    "op_why_host_managed": "The maintainers alone run this server: operator only.",
    "op_why_no_roles": "Managers are given by the host on this portal: operator only.",
    "op_why_not_allowed": "Only the server's owners and the maintainers make managers.",
    "op_why_already": "{person} manages it already.",
    "op_suggestions_heading": "Operators who could manage it",
    "op_suggestion": "{person} plays as {name}",
    "op_inventory": "set by the administrator",
    "bans_heading": "Banned",
    "ban_reason": "Reason (optional)",
    "ban_reason_hint": "Up to 100 characters; the player sees it when they try to join.",
    "ban_when": "Banned {time} by {by}",
    "ban_why": "Reason: {reason}",
    "ban_until": "Until {time}",
    "player_ban_ip_name": "Ban {name}'s address",
    "ip_bans_heading": "Banned addresses",
    "ip_bans_hint": "Only the server's owner and the administrators see these addresses: they are personal data.",
    "player_reset": "Delete a player's data",
    "player_reset_keep": "Keep the data",
    "player_reset_what": (
        "The named player's inventory, ender chest, position, statistics and advancements are deleted;"
        " they start afresh at the spawn. The world is backed up first."
    ),
    "player_reset_stop_first": "A player's data can be deleted while the server is stopped or sleeping.",
    "player_reset_confirm_label": "Type the name above again",
    "player_reset_button": "Delete this player's data",
    "action_ban_ip": "Address banned",
    "action_pardon_ip": "Address ban lifted",
    "action_reset_player": "Player data deleted",
    "action_new_world": "New world",
    "action_reset_dimension": "Dimension reset",
    "backup_download_now": "Back up and download",
    "backup_download_hint": (
        "Back up and download makes a copy of the world as it is now, also while it runs; its download appears"
        " here when it is ready."
    ),
    "download_ready": "Your copy of {date} is ready.",
    "m_download_asked": "Asked: the world is being copied. Its download appears here when it is ready.",
    "world_heading": "The world",
    "world_seed": "Seed",
    "world_seed_unknown": "not known",
    "world_seed_hint": "Empty: a random one. Letters, digits and a few signs, at most 32.",
    "world_type": "World type",
    "world_structures": "Villages and other structures",
    "world_dimensions": "Dimensions",
    "world_hint": (
        "A new world or a reset stops the server (with a countdown in the game), backs the world up first and"
        " starts it again. The whitelist, operators, bans and settings stay."
    ),
    "world_keep": "Keep the world",
    "world_backup_first": "The world as it is is backed up first; the backups page can bring it back.",
    "world_keep_seed": "Use the world's own seed again (the same landscape, everything built gone)",
    "world_confirm": "Type the server's name ({id}) to confirm",
    "new_world": "New world",
    "new_world_what": (
        "Everything in the world is replaced by a new one: buildings, inventories, the Nether and the End."
    ),
    "new_world_confirm": "Make a new world",
    "reset_nether": "Reset the Nether",
    "reset_nether_what": "The Nether is made anew when someone enters it; the overworld and the End stay.",
    "reset_end": "Reset the End",
    "reset_end_what": (
        "The End is made anew (the dragon too) when someone enters it; the overworld and the Nether stay."
    ),
    "level_type_normal": "Normal",
    "level_type_flat": "Superflat",
    "level_type_large_biomes": "Large biomes",
    "level_type_amplified": "Amplified",
    "level_type_single_biome": "Single biome",
    "level_type_other": "Other",
    "dimension_overworld": "Overworld",
    "dimension_nether": "Nether",
    "dimension_end": "End",
    "m_new_world_asked": "Asked: the server stops, backs the world up and starts with a new world.",
    "m_reset_dimension_asked": "Asked: the server stops, backs the world up and starts with that dimension reset.",
    "m_world_confirm": "Type the server's name exactly to confirm.",
    "m_world_invalid": "That is no seed, world type or dimension the server takes.",
    "m_world_unsupported": "This server's host cannot make new worlds yet.",
    "action_gamerules": "Game rules",
    "action_file_write": "File change",
    "rules_heading": "Game rules",
    "rule_range": "{least} to {most}",
    "rule_raids": "Raids happen",
    "rules_hint": (
        "The common game rules as the server has them; a change applies at once while it runs, else at its next start."
    ),
    "rules_read": "As read on {time}.",
    "rules_none": "The server reported none of the game rules this page offers; the console can still change others.",
    "rules_button": "Save the game rules",
    "m_gamerules_asked": "Asked: the game rules change at once while the server runs, else at its next start.",
    "m_gamerules_unknown": "The server's game rules are not known yet; look again in a minute.",
    "rule_keepInventory": "Keep inventory after death",
    "rule_doDaylightCycle": "Day and night pass",
    "rule_doWeatherCycle": "Weather changes",
    "rule_doMobSpawning": "Mobs spawn",
    "rule_mobGriefing": "Mobs change blocks (creepers, endermen)",
    "rule_doFireTick": "Fire spreads",
    "rule_doInsomnia": "Phantoms come to sleepless players",
    "rule_doImmediateRespawn": "Respawn at once (no death screen)",
    "rule_naturalRegeneration": "Health regenerates",
    "rule_showDeathMessages": "Death messages in the chat",
    "rule_announceAdvancements": "Advancements in the chat",
    "rule_doPatrolSpawning": "Pillager patrols",
    "rule_doTraderSpawning": "Wandering traders",
    "rule_disableRaids": "Raids switched off",
    "rule_doEntityDrops": "Minecarts and frames drop items",
    "rule_doTileDrops": "Broken blocks drop items",
    "rule_fallDamage": "Fall damage",
    "rule_fireDamage": "Fire damage",
    "rule_drowningDamage": "Drowning damage",
    "rule_freezeDamage": "Freezing damage",
    "rule_forgiveDeadPlayers": "Angry mobs forgive dead players",
    "rule_universalAnger": "Angry mobs attack anyone",
    "rule_doVinesSpread": "Vines grow",
    "rule_playersSleepingPercentage": "Players asleep to skip the night (%)",
    "rule_randomTickSpeed": "Random tick speed (crops, leaves; 3 normal)",
    "rule_spawnRadius": "Spawn radius (blocks)",
    "ctl_unknown_player": "The server has no data for that player.",
    "nobody_banned": "Nobody is banned.",
    "settings_heading": "Settings",
    "settings_change": "Change them on Options",
    "setting_not_known": "not known yet",
    "settings_pending": "Changed settings apply at the next start",
    # The options page (server.properties beyond the server page's settings).
    "nav_options": "Options",
    "options_title": "Options",
    "options_intro": "Every setting of the server, saved together by the button at the end.",
    "options_basics": "The basics",
    "options_basics_when": (
        "The difficulty and the default game mode apply at once; the others at the server's next start."
        " What the administrator sets cannot be changed here."
    ),
    "options_group_when": "These apply at the server's next start.",
    "options_read": "As the server's own server.properties says ({time}).",
    "options_not_read": "The server's own server.properties is not known yet: the values asked for are shown.",
    "options_game": "Game",
    "options_world": "World",
    "options_look": "Server list",
    "options_resource_pack": "Resource pack",
    "option_hardcore": "Hardcore",
    "option_hardcore_hint": "One life: who dies becomes a spectator. Meant for a new world.",
    "option_force_gamemode": "Force the default game mode",
    "option_force_gamemode_hint": "Players get the default game mode each time they join.",
    "option_enable_command_block": "Command blocks",
    "option_command_blocks_owners": "Only the server's owner and the administrators can switch them on.",
    "option_allow_flight": "Allow flight",
    "option_allow_flight_hint": "Without it, the server kicks players whose mods let them fly.",
    "option_spawn_protection": "Spawn protection (blocks around the spawn)",
    "option_spawn_protection_hint": "Only operators build there; 0 switches it off.",
    "option_allow_nether": "The Nether",
    "option_spawn_monsters": "Monsters",
    "option_spawn_animals": "Animals",
    "option_spawn_npcs": "Villagers",
    "option_motd": "Message in the server list",
    "option_motd_hint": "Two lines at most; § with a code colours or formats what follows.",
    "option_resource_pack": "Resource pack address",
    "option_resource_pack_hint": "An https address of a .zip; empty for none.",
    "option_resource_pack_sha1": "Resource pack SHA-1",
    "option_resource_pack_sha1_hint": "40 hexadecimal digits; players' games check the download with it.",
    "option_require_resource_pack": "Players must accept the resource pack",
    "option_asked": "Changed; applies at the next start (the server has {value} now).",
    "option_none": "none",
    "motd_preview": "Now:",
    "motd_asked": "Next start:",
    "motd_codes": "Formatting codes",
    "motd_codes_hint": (
        "Type § and a code before the text it formats; a colour ends bold and the like, §r ends everything."
        " Each line holds {line} characters, the codes not counted."
    ),
    "motd_code_0": "black",
    "motd_code_1": "dark blue",
    "motd_code_2": "dark green",
    "motd_code_3": "dark aqua",
    "motd_code_4": "dark red",
    "motd_code_5": "dark purple",
    "motd_code_6": "gold",
    "motd_code_7": "grey",
    "motd_code_8": "dark grey",
    "motd_code_9": "blue",
    "motd_code_a": "green",
    "motd_code_b": "aqua",
    "motd_code_c": "red",
    "motd_code_d": "light purple",
    "motd_code_e": "yellow",
    "motd_code_f": "white",
    "motd_code_k": "obfuscated",
    "motd_code_l": "bold",
    "motd_code_m": "strikethrough",
    "motd_code_n": "underlined",
    "motd_code_o": "italic",
    "motd_code_r": "reset",
    "setting_difficulty": "Difficulty",
    "setting_gamemode": "Default game mode",
    "setting_pvp": "Players can hurt each other (PvP)",
    "setting_view_distance": "View distance (chunks)",
    "setting_simulation_distance": "Simulation distance (chunks)",
    "setting_max_players": "Most players at once",
    # A setting whose value the host has not reported: left as it is unless another is chosen.
    "setting_unknown": "(as the server has it)",
    "setting_locked": "Set by the administrator.",
    "setting_now": "Applies at once.",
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
    "backup_reason_stop": "made when the server stopped",
    "backup_reason_sleep": "made when the server went to sleep",
    "backup_label": "Name (optional)",
    "backup_label_hint": "Letters, digits, spaces and . + ( ) -, at most 40; e.g. before the dragon fight.",
    "m_backup_label": (
        "That name has characters a backup's name cannot have; use letters, digits, spaces and . + ( ) -."
    ),
    "backup_restore": "Restore",
    "backup_restore_confirm": "Replace the world with this backup",
    "backup_restore_keep": "Do not restore",
    "backup_restore_what": "The world goes back to {date}.",
    "backup_restore_safe": "Everything built since is in the backup made first, so it can come back.",
    "backup_restore_players": "Players online are disconnected for a few minutes.",
    "backups_safe": "A restore never loses the world as it is: it is backed up first and shows in this list.",
    # The messages after a control form.
    "m_start_asked": (
        "The server starts: a minute or two, several minutes with many mods. This page shows each step and"
        " when it is online."
    ),
    "m_stop_asked": (
        "The server stops after warning the players; this page shows the countdown when the server reports it."
    ),
    "m_restart_asked": (
        "The server restarts after warning the players: the countdown, the save, the stop and the start each"
        " show here when the server reports them."
    ),
    "m_settings_asked": "Sent; the recent actions below show when it is done.",
    "m_player_asked": "Sent; the recent actions below show when it is done.",
    "m_command_asked": "Sent to the server's console; its answer shows below.",
    "m_console_empty": "Type a command first.",
    "m_console_long": "That command is too long (at most 256 characters).",
    "m_console_bad": "That is no command: one line, starting with the command's name, without control characters.",
    "m_console_not_allowed": "Managers may send the commands listed above alone; ask the server's owner for others.",
    "m_console_not_running": "The server does not run: start it, then send the command.",
    "m_console_rate": "That is many commands at once: wait a minute and send it again.",
    "backup_making": "A new backup is being made",
    "backup_making_hint": "It shows here when it is done (this page updates itself).",
    "m_backup_asked": "The world is backed up within a minute or two; the backup shows below when it is there.",
    "m_restore_asked": "The restore begins shortly; this page shows how it goes. The world is backed up first.",
    "m_action_waiting": "That is asked for already and not done yet; the bar above shows how it goes.",
    "m_server_running": "The server runs already, or is being changed.",
    "m_start_waiting": "A start is under way already.",
    "m_start_limit": "You have started the server often enough this hour; try again later.",
    "m_control_waiting": "Enough actions are waiting already; try again in a few minutes.",
    "m_settings_invalid": "A setting had a value it cannot take.",
    "m_settings_none": "Nothing to change.",
    "m_settings_command_blocks": "Only the server's owner and the administrators can switch command blocks on.",
    "m_options_asked": "Sent; the server takes the changed options at its next start.",
    "m_player_action": "No such action.",
    "m_player_name": "That is no Minecraft name: 3 to 16 letters, digits or _.",
    "m_player_reason": 'A reason is one line of up to 100 characters, without " \\ $ ` or §.',
    "m_player_owners": "Only the server's owner and the administrators can do that.",
    "m_player_confirm": "The name typed again did not match.",
    "m_player_not_online": "An address can be banned only while the player is online.",
    "m_player_unknown_ip": "The server does not list that address.",
    "m_player_reset_running": "Stop the server first: a player's data can only be deleted while it does not run.",
    "m_stale": "That form was sent already; look at the list below.",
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
    "role_moderator": "you moderate it",
    "role_player": "you play",
    "role_viewer": "you may look",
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
    "registry_word_creating": "Being made",
    "registry_word_deleting": "Being deleted",
    "registry_word_failed": "Went wrong",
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
    "moderators_only": "This page is for the server's moderators, managers and the maintainers only.",
    "owners_only": "This is for the server's owners and the maintainers only.",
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
    "ctl_timeout": "The server's console did not answer in time.",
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
    "srv_not_allowed_tier": (
        "Not allowed: the host does not change this server's memory from here (its configuration is"
        " the host's own, or the tier is not offered); ask the administrator."
    ),
    "srv_busy": "The server was busy; try again in a few minutes.",
    "srv_error": "Something went wrong; a maintainer has been told.",
    "new_title": "A new server",
    "new_intro": (
        "A server of its own: its own world, whitelist, modpack, backups and settings. Players reach it at"
        " <name>.minecraft…; one server runs at a time, and each sleeps when nobody plays."
    ),
    "new_count": "Servers now: {existing}; at most {most} may exist.",
    "new_closed_limit_existing": "There are as many servers as there may be: delete one first.",
    "new_closed_no_space": "The disk has not enough room for another server now; tell the administrator.",
    "new_name_label": "Name",
    "new_name_hint": (
        "Its address and the way it is named everywhere, for good: 3 to 20 lower-case letters, digits and -,"
        " starting with a letter, not ending in - and no --."
    ),
    "new_title_label": "Title",
    "title_hint": "What the pages and Minecraft's server list show: 1 to 40 letters, digits, spaces and .,!?'()+&:-",
    "tier_label": "Memory tier",
    "tier_hint": "The server's memory; what each tier suits is a rough guide.",
    # A tier as its choice says it (ui.tier_text): its memory, then roughly what it suits.
    "tier_option": "{name}: {memory} of memory, {guide}",
    "tier_guide_vanilla": "for vanilla with a few players",
    "tier_guide_light": "for vanilla or a light modpack",
    "tier_guide_most": "for most modpacks",
    "tier_guide_large": "for large modpacks or more players",
    "pack_from_label": "Start with the modpack of",
    "pack_from_hint": "Optional: the new server gets a copy of that server's modpack; else upload one later.",
    "pack_from_none": "none: the software below (upload a modpack later)",
    "new_version_label": "Software and Minecraft version",
    "new_version_hint": (
        "Without a modpack to copy: Vanilla (Fabric), or Paper or Purpur for plugins where offered; a normal Java"
        " client of this version joins. A copied modpack brings its own version. Minecraft cannot go back to an older"
        " version once the world is made."
    ),
    "new_button": "Make the server",
    "reserved_heading": "Names that cannot be taken",
    "deleted_title": "Deleted servers",
    "deleted_intro": (
        "A deleted server waits {days} days with its world and backups, then it is gone for good. Until then a"
        " maintainer can bring it back, as long as no other server has its name."
    ),
    "deleted_meta": "deleted {deleted}, gone for good after {purge}",
    "deleted_taken": "Another server has its name now.",
    "deleted_coming_back": "Being brought back: the host has the request.",
    "undelete_button": "Bring it back",
    "deleted_none": "No deleted server is waiting.",
    "access_title": "Access",
    "access_intro": (
        "Who owns and manages this server. Its managers start and stop it, change its settings and players,"
        " decide on sign-ups and restore backups; packs and imports stay with the maintainers."
    ),
    "grant_stale": "no longer counts (no longer in the {group} group)",
    "revoke_button": "Take back",
    "revoke_keep": "Keep it",
    "revoke_what": "{name} no longer manages this server: no starts, settings or players for them here.",
    "revoke_name": "Take it back from {name}",
    "no_managers": "Nobody manages it besides the maintainers.",
    "grant_label": "Give its management to",
    "grant_hint": "Someone in the {group} group.",
    "grant_button": "Give",
    "grant_nobody": "Everybody in the {group} group manages it already, or the group is not known yet.",
    "title_heading": "Title",
    "title_label": "New title",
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
    "m_tier_asked": (
        "Sent; once the host has changed it, it applies at the server's next start: restart it on its page to"
        " apply it sooner."
    ),
    "m_host_managed": "The host manages this server itself: it is not deleted, nor its memory changed, from here.",
    "host_managed_note": (
        "The host manages this server itself (its own configuration): it cannot be deleted, nor its memory"
        " changed, from here."
    ),
    "host_managed_note_tier": (
        "The host manages this server itself (its own configuration): it cannot be deleted from here; its"
        " memory can be changed below."
    ),
    "outcome_unseen": "The host has not taken the request yet; this page shows its answer when it comes.",
    "outcome_queued": "The request waits for the host; this page shows its answer when it comes.",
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
    # Roles granted in the portal (policy.py): the access page's and the roles page's.
    "roles_heading": "Roles",
    "roles_intro": (
        "Roles given here count at once. An owner does everything on the server and gives roles there; a manager"
        " starts, stops and restarts it, changes its settings, players, operators and mods; a moderator starts,"
        " stops and restarts it, reads its log, kicks and bans players and makes backups; a player joins and"
        " starts it; a viewer sees its status."
    ),
    "roles_none": "No role given here yet.",
    "roles_by": "given by {by}, {at}",
    "roles_person_label": "Person",
    "roles_role_label": "Role",
    "roles_grant_button": "Give the role",
    "roles_revoke": "Take it back",
    "roles_revoke_what": "{name} is no longer {role} and loses what the role lets them do.",
    "roles_revoke_name": "Take it back from {name}",
    "roles_title": "Roles",
    "roles_global_heading": "On every server",
    "roles_global_intro": "A player or viewer of every server (the maintainers come from the sign-in's groups alone).",
    "roles_servers_heading": "On one server",
    "roles_nobody": "There is nobody to give a role to (the portal's list of people is not known).",
    "roles_off": "Roles are given on this portal by the sign-in's groups alone.",
    "role_name_owner": "owner",
    "role_name_manager": "manager",
    "role_name_moderator": "moderator",
    "role_name_player": "player",
    "role_name_viewer": "viewer",
    "nav_roles": "Roles",
    "m_role_granted": "The role is given.",
    "m_role_revoked": "The role is taken back.",
    "m_role_held": "That person has that role already.",
    "m_role_unknown": "That role is not given (any more).",
    "m_role_refused": "You may not give or take back that role there.",
    "m_roles_full": "There are as many roles as there may be.",
    "m_roles_off": "Roles are given on this portal by the sign-in's groups alone.",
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
    "signin_failed": (
        "The sign-in did not work: the sign-in service may be slow or away for a moment, or the sign-in"
        " took too long. Please try again."
    ),
    "signin_again": "Sign in again",
    # The local accounts (LOCAL_ACCOUNTS=1): the sign-in page, an invite's page, the passkeys.
    "signin_title": "Sign in",
    "signin_issuer_intro": "Members sign in with their usual account.",
    "signin_issuer": "Sign in with {issuer}",
    "signin_passkey_heading": "Invited by a maintainer?",
    "signin_passkey_intro": "Sign in with the passkey you made from your invite: your phone, computer or security key.",
    "signin_passkey_button": "Sign in with a passkey",
    "passkey_not_done": (
        "The passkey did not work here: it was cancelled, or this browser cannot use passkeys. Please try again,"
        " or ask a maintainer for a new invite."
    ),
    "passkey_waiting": "Waiting for your passkey: confirm on your device (fingerprint, face or PIN).",
    "passkey_sending": "Checking it…",
    "passkey_renewed": "This page was open a while and has been renewed: press the button again.",
    "passkey_noscript": "Passkeys need JavaScript: please turn it on for this page.",
    "invite_title": "Your invite",
    "invite_hello": "Welcome, {name}",
    "invite_intro": (
        "A maintainer invited you to {site}. Make a passkey to sign in from now on: no password, your device"
        " checks it is you (a fingerprint, your face or its PIN)."
    ),
    "invite_how": "This link works once and for a few days. Keep the passkey: with it you sign in on the sign-in page.",
    "invite_again": "The passkey you make now replaces the ones you had.",
    "invite_button": "Make my passkey",
    "invite_invalid": (
        "This invite does not work: it was used, has expired or was revoked. Ask a maintainer for a new one."
    ),
    "m_passkey_failed": "The passkey was not taken. Please try again.",
    "m_passkey_expired": "That took too long, or the page was old. Please try again.",
    "m_passkey_taken": "That passkey belongs to another account already.",
    "m_passkey_ready": "Your passkey is made and you are signed in. Add your Minecraft name below.",
    # Passwords, authenticator apps and mailed links (local accounts).
    "signin_password_heading": "Or with your password",
    "signin_login_label": "Login name",
    "password_label": "Password",
    "signin_password_button": "Sign in with a password",
    "signin_email_heading": "Or with a link by mail",
    "email_label": "Mail address",
    "signin_email_hint": (
        "If an account has this address (verified), a sign-in link is mailed to it. It usually arrives within a"
        " minute and works once, for 15 minutes."
    ),
    "signin_email_button": "Mail me a sign-in link",
    "invite_password_heading": "No passkey? Set a password",
    "invite_password_intro": (
        "A passkey is safer and easier; if your device cannot make one, set a password instead. Your login name"
        " is {login}."
    ),
    "invite_password_button": "Set my password",
    "password_new_label": "New password",
    "password_confirm_label": "The new password again",
    "password_current_label": "Your password now",
    "password_hint": (
        "At least {most} characters; not a common password, nor your name or login. A few words of your own make a"
        " good one."
    ),
    "password_set_heading": "Set a password",
    "password_change_heading": "Change your password",
    "password_save": "Save the password",
    "totp_heading": "Your authenticator's code",
    "totp_code_label": "The 6-digit code your authenticator app shows",
    "totp_button": "Sign in",
    "totp_code_hint": "It changes every 30 seconds; type the one shown now.",
    "totp_lost": (
        "Lost the app or the phone? Ask an admin to remove the authenticator from your account: then your"
        " password alone signs you in, and you add a new one on your profile."
    ),
    "totp_back": "Back to the other ways to sign in",
    "totp_setup_title": "Add an authenticator app",
    "totp_setup_intro": (
        "Add this key to an authenticator app (any that takes TOTP), then type the code it shows. From then on a"
        " password sign-in asks for a code too."
    ),
    "totp_key": "Key",
    "totp_uri": "Link for the app",
    "totp_confirm": "Confirm",
    "totp_add": "Add an authenticator app",
    "totp_remove": "Remove the authenticator app",
    "totp_recommended": "Recommended: an authenticator app makes your password alone not enough to sign in.",
    "methods_heading": "How you sign in",
    "methods_passkeys": "Passkeys",
    "methods_totp": "Authenticator app",
    "methods_yes": "yes",
    "methods_no": "none",
    "methods_verified": "verified",
    "methods_unverified": "not verified yet",
    "email_hint": "For sign-in links; a link to verify it is mailed first.",
    "email_save": "Save the address",
    "email_by_admin": "A maintainer sets your mail address (or set a password first to change it yourself).",
    "link_signin_title": "Sign in",
    "link_signin_button": "Sign in as {name}",
    "link_verify_title": "Verify your mail address",
    "link_verify_button": "Verify it for {name}",
    "link_invalid": "This link does not work: it was used, has expired or is not for this address any more.",
    "mail_signin_subject": "Sign in to {site}",
    "mail_signin_body": (
        "Someone (hopefully you) asked to sign in with this address. The link works once, for 15 minutes:\n\n{link}\n\n"
        "If it was not you, ignore this mail."
    ),
    "mail_verify_subject": "Verify your mail address for {site}",
    "mail_verify_body": "Open this link to verify your mail address (it works once, for a day):\n\n{link}\n",
    "m_password_failed": (
        "That did not work. Check your login name, password or code, and try again later if it keeps failing."
    ),
    "m_password_ready": "Your password is set and you are signed in. Add your Minecraft name below.",
    "m_password_changed": "Your password is changed; your other sessions are signed out.",
    "m_password_short": "That password is too short.",
    "m_password_long": "That password is too long or has characters that cannot be typed.",
    "m_password_common": "That password is one of the most common ones: choose another.",
    "m_password_name": "That password holds your name, login or the site's name: choose another.",
    "m_password_simple": "That password repeats too little: choose another.",
    "m_password_mismatch": "The two passwords were not the same.",
    "m_password_wrong": "Your password now was not right.",
    "m_sign_in_again": "To set a first password, sign out and sign in again, then set it within ten minutes.",
    "m_totp_added": "The authenticator app is added: a password sign-in asks for its code from now on.",
    "m_totp_removed": "The authenticator app is removed.",
    "m_totp_wrong": "That code was not right; try the next one.",
    "m_email_sent": (
        "If an account has that address (verified), a sign-in link is on its way: it usually arrives within a"
        " minute and works once, for 15 minutes. Nothing after a few minutes? Look in the spam folder; at most"
        " three links an hour are sent to an address, so wait a while before asking again, or ask an admin."
    ),
    "m_email_check": (
        "Saved: open the link mailed to the address to verify it (it usually arrives within a minute; look in"
        " the spam folder too). Nothing came? Send it again below."
    ),
    "m_email_resent": (
        "If the address is not verified yet, a new link is on its way (at most a few an hour). Look in the spam"
        " folder too."
    ),
    "email_resend": "Send the verification link again",
    "accounts_mail_failed": (
        "The last mail could not be sent ({when}: {reason}). Look at the mail settings and the log."
    ),
    "m_email_verified": "The mail address is verified.",
    "m_email_invalid": "That is no mail address.",
    "m_email_taken": "Another account has that address verified already.",
    "signin_provider": "Sign in with {provider}",
    "invite_provider_heading": "Or use an account you have",
    "invite_provider_intro": "Link it now and sign in with it from then on; the portal keeps its user number alone.",
    "invite_provider_button": "Link my {provider} account",
    "provider_linked_note": "Your {provider} account is linked: you may sign in with it.",
    "provider_link": "Link my {provider} account",
    "provider_unlink": "Unlink {provider}",
    "provider_by_invite": (
        "To link {provider}, ask a maintainer for a new invite and link it there (or set a password first)."
    ),
    "accounts_unlink": "Unlink {provider}",
    "m_provider_linked": "Linked: you may sign in with it from now on.",
    "m_provider_unlinked": "Unlinked; your other sessions are signed out.",
    "m_provider_unknown": "That account is linked to nobody here. Ask a maintainer for an invite, and link it there.",
    "m_provider_cancelled": "The sign-in was cancelled.",
    "m_identity_taken": "That account is linked to another friend's already.",
    "m_account_unlink_provider": "The link is removed; the friend is signed out.",
    "accounts_methods": "signs in with",
    "accounts_new_email": "Their mail address (optional)",
    "accounts_new_email_hint": "For sign-in links by mail; a link to verify it is mailed to them.",
    "accounts_revoke_password": "Revoke the password",
    "accounts_revoke_totp": "Revoke the authenticator",
    "accounts_remove_email": "Remove the mail address",
    "m_account_revoke_password": "The password (and its authenticator) is revoked; the friend is signed out.",
    "m_account_revoke_totp": "The authenticator app is revoked; the friend is signed out.",
    "m_account_remove_email": "The mail address is removed.",
    # The local accounts' page (the admins').
    "nav_accounts": "Accounts",
    "accounts_title": "Accounts",
    "accounts_intro": (
        "Friends without an account of their own get one here: make it, then send them the invite's link. They"
        " make a passkey with it. Such an account is never a maintainer and has roles on single servers alone:"
        " choose them here, or on a server's Access page."
    ),
    "accounts_new_label": "A friend's name",
    "accounts_new_hint": "As the pages show it; it can be changed later.",
    "accounts_new_servers": "Plays on",
    "accounts_new_button": "Make the account and its invite",
    "accounts_link_heading": "The invite's link",
    "accounts_link_intro": (
        "Send it to the friend yourself; it works once, for {days} days, and is shown only now. A new invite"
        " replaces it."
    ),
    "accounts_link_label": "Link",
    "accounts_list_heading": "The accounts",
    "accounts_none": "No account yet.",
    "accounts_made": "made by {by}, {at}",
    "accounts_last": "last signed in {at}",
    "accounts_never": "never signed in",
    "accounts_disabled": "disabled",
    "accounts_passkeys": "passkeys: {count}",
    "accounts_invite_until": "invite until {at}",
    "accounts_invite_expired": "invite expired {at}",
    "accounts_invite": "New invite",
    "accounts_revoke_invite": "Revoke the invite",
    "accounts_disable": "Disable",
    "accounts_disable_what": "{name} can no longer sign in (with any method) until the account is enabled again.",
    "accounts_disable_name": "Disable {name}",
    "accounts_enable": "Enable",
    "accounts_rename": "Rename",
    "accounts_rename_keep": "Keep the name",
    "accounts_new_name": "New name",
    "accounts_keep": "Keep it",
    "accounts_revoke_passkeys": "Revoke the passkeys",
    "accounts_revoke_passkeys_what": "{name} is signed out and cannot sign in until they use a new invite.",
    "accounts_remove": "Remove",
    "accounts_remove_what": (
        "{name}'s account is removed for good with its roles, and they are signed out. Their sign-ups stay."
    ),
    "accounts_remove_confirm": "Remove {name}",
    "m_account_name": "That name cannot be used: 1 to 64 characters.",
    "m_account_unknown": "That account is not there (any more).",
    "m_accounts_full": "There are as many accounts as there may be.",
    "m_account_revoke_invite": "The invite no longer works.",
    "m_account_rename": "The account is renamed.",
    "m_account_disable": "The account is disabled and signed out.",
    "m_account_enable": "The account is enabled.",
    "m_account_remove": "The account is removed.",
    "m_account_revoke_passkeys": "The passkeys are revoked; a new invite lets the friend make another.",
    # The server's icon (its options page, packs.ICON; the host copies it into the server).
    "icon_heading": "Server icon",
    "icon_intro": (
        "The picture players see beside the server in Minecraft's server list: a PNG of exactly {size} × {size}"
        " pixels. It shows from the server's next start."
    ),
    "icon_alt": "The server's icon",
    "icon_none": "No icon yet: Minecraft shows its default.",
    "icon_label": "A PNG file",
    "icon_hint": "Exactly {size} × {size} pixels; it is drawn again here, so only the picture is kept.",
    "icon_upload": "Upload the icon",
    "icon_remove": "Remove the icon",
    "m_icon_saved": "The icon is saved; it shows from the server's next start.",
    "m_icon_removed": "The icon is removed; from the server's next start Minecraft shows its default.",
    "m_icon_off": "The host does not take server icons.",
    # The resource pack's page (resourcepack.html, resourcepack_project.html) and the server page's fact.
    "nav_resource_pack": "Resource pack",
    "resource_pack_title": "Resource pack",
    "resource_pack_intro": (
        "Minecraft offers the server's resource pack to every player who joins: it changes how the game looks"
        " and sounds for them. Changes take effect at the server's next start."
    ),
    "pack_now": "What the server offers now",
    "pack_now_none": "No resource pack.",
    "pack_now_unknown": "Not known yet: the server has not told its settings since it started.",
    "pack_own": "Its own pack (from its modpack or an address set below):",
    "pack_required": "players must accept it",
    "pack_optional": "players may decline it",
    "pack_chosen_heading": "Chosen from Modrinth",
    "pack_chosen_none": "None chosen.",
    "pack_removed": "Removed.",
    "pack_removing": "Until its next start, the pack chosen before:",
    "pack_removed_hint_pending": "The host takes the removal within a few minutes.",
    "pack_removed_hint_checking": "The host takes the removal within a few minutes.",
    "pack_removed_hint_ready": "From its next start the server offers what it had before a pack was chosen here.",
    "pack_chosen_meta": "chosen by {user}, {date}",
    "pack_outdated": "(chosen for Minecraft {version})",
    "pack_prompt_shown": "asks “{prompt}”",
    "pack_state_pending": "waiting for the host",
    "pack_state_checking": "being checked",
    "pack_state_ready": "checked, at the next start",
    "pack_state_applied": "offered to players",
    "pack_state_refused": "refused",
    "pack_hint_pending": "The host checks the file from Modrinth within a few minutes.",
    "pack_hint_checking": (
        "The host is downloading the file once to check it; it tries again if Modrinth does not answer."
    ),
    "pack_hint_ready": "Checked: the server offers it from its next start.",
    "pack_refused_bad_request": "The host refused it: the choice is not as it should be. Choose it again.",
    "pack_refused_not_allowed": "The host refused it: whoever chose it last may not change this server's pack.",
    "pack_refused_not_cdn": "The host refused it: its file is not on Modrinth's own servers.",
    "pack_refused_too_big": "The host refused it: its file is larger than Minecraft takes (250 MB).",
    "pack_refused_api": "The host refused it: Modrinth no longer lists that file for the version. Choose it again.",
    "pack_refused_download": "The host refused it: the file could not be downloaded from Modrinth.",
    "pack_refused_hash": "The host refused it: the downloaded file is not the one Modrinth names.",
    "pack_refused_locked": "The host refused it: the administrator sets this server's resource pack.",
    "pack_refused_error": "The host refused it.",
    "pack_replaces_own": (
        "Your choice replaces the server's own pack from its next start; removing it brings that back."
    ),
    "pack_own_keep": "To keep the server's own pack, choose nothing here; a pack chosen below replaces it.",
    "pack_required_label": "Players must accept it (they cannot join without it)",
    "pack_prompt_label": "Message on the download question",
    "pack_prompt_hint": "Up to {count} characters; empty for Minecraft's own text.",
    "pack_options_save": "Save",
    "pack_no_version": "The server's Minecraft version is not known yet: a pack can be chosen once it has started.",
    "pack_remove_what": "From its next start the server no longer offers {title}.",
    "pack_remove_confirm": "Remove {title}",
    "pack_find": "Find a resource pack",
    "pack_found": "{count} resource packs for Minecraft {version} match.",
    "pack_popular": "The most downloaded of the {count} resource packs for Minecraft {version}.",
    "pack_open": "Choose…",
    "pack_is_chosen": "chosen",
    "pack_back": "Back to the resource pack",
    "pack_choose_hint": (
        "Choosing a version replaces the server's pack; players download it from Modrinth when they join."
    ),
    "pack_versions_heading": "Versions for Minecraft {version}",
    "pack_no_versions": "Modrinth lists no version of it for Minecraft {version}.",
    "pack_too_big": "too large for Minecraft",
    "pack_choose": "Choose this version",
    "pack_address_heading": "By address",
    "pack_address_intro": "A pack of your own at an https address, as server.properties takes it.",
    "pack_address_modrinth": "A pack chosen from Modrinth above takes its place.",
    "fact_resource_pack": "Resource pack",
    "fact_resource_pack_own": "the server's own",
    "fact_resource_pack_required": "players must accept it when they join",
    "fact_resource_pack_optional": "offered when players join",
    "m_pack_chosen": "Chosen. The host checks the file; the server offers it from its next start.",
    "m_pack_changed": "Changed. The host checks the file; the server offers it from its next start.",
    "m_pack_saved": "Saved. It applies at the server's next start.",
    "m_pack_removed": "Removed. The server no longer offers it from its next start.",
    "m_pack_none": "No resource pack is chosen.",
    "m_pack_invalid": "That change cannot be made.",
    "m_pack_stale": "That offer is too old or the server changed since; choose again.",
    "m_pack_prompt": "The message: at most 160 characters, no backslash.",
    "m_pack_off": "This server takes no resource pack from Modrinth.",
    "m_icon_nofile": "Choose a PNG file first.",
    "m_icon_invalid": "That file is no PNG this page can take (an ordinary, not interlaced PNG, at most 256 KB).",
    "m_icon_size": "The icon must be exactly 64 × 64 pixels.",
    "m_icon_missing": "There is no icon to remove.",
    # A server's log shared at mclo.gs (its log page; MCLOGS_API).
    "share_heading": "Share the log",
    "share_intro": (
        "To ask for help elsewhere: every line of the log, as it is when you share it, goes to {site}, a public"
        " paste site for Minecraft logs (run by Aternos), which points out known errors. Addresses, mail"
        " addresses and secrets are hidden as here; player names and chat stay in it. Anyone with the link can"
        " read it until you take it down here (for a day) or it expires there."
    ),
    "share_confirm": "I know the log becomes readable by anyone with the link at {site}",
    "share_button": "Share the log",
    "share_link": "You shared it {date}:",
    "share_remove": "Take it down",
    "share_keep": "Keep it online",
    "share_remove_what": "The shared log is deleted at mclo.gs; the link stops working for everyone who has it.",
    "m_share_done": "The log is shared; its link is below.",
    "m_share_removed": "The shared log is taken down.",
    "m_share_off": "Sharing the log is not set up here.",
    "m_share_confirm": "Tick that you know the log becomes public first.",
    "m_share_empty": "There is no log to share yet.",
    "m_share_rate": "You shared logs often in the last hour; try again later.",
    "m_share_failed": "The paste site did not answer as it should; nothing changed. Try again later.",
    "m_share_missing": "There is no shared log of yours to take down (or the portal restarted since).",
    # A copy of a server, its world and all (its access page; the host's duplicate).
    "lifecycle_duplicate": "Copy {server}",
    "duplicate_heading": "Duplicate the server",
    "duplicate_intro": (
        "A new server with a copy of this one: its world, modpack, extra mods and settings. You become its"
        " owner; its whitelist, operators and bans start empty, and nobody else manages it until you say so."
        " It counts towards the servers there may be."
    ),
    "duplicate_button": "Duplicate",
    "m_duplicate_asked": "Sent; the host copies the server within a few minutes (its state shows below).",
    "m_duplicate_off": "The host does not duplicate servers.",
    # A person's crash mails (their profile; the host's monitor sends them).
    "notify_heading": "Crash mails",
    "notify_intro": (
        "A mail when one of your servers crashes or does not come up, with what the host found and a link to"
        " its log. Off unless you choose it."
    ),
    "notify_legend": "Mail me when",
    "notify_choice_off": "never",
    "notify_choice_owned": "a server I own crashes",
    "notify_choice_managed": "a server I own or manage crashes",
    "notify_now_off": "You get no crash mails.",
    "notify_now_owned": "Crash mails of the servers you own go to {email}.",
    "notify_now_managed": "Crash mails of the servers you own or manage go to {email}.",
    "notify_email_changed": "Your mail address is {email} now: save again to have them sent there.",
    "notify_no_email": (
        "Crash mails need a mail address, and your sign-in has none (a local account's must be verified)."
    ),
    "notify_save": "Save",
    "m_notify_saved": "Saved: crash mails go to your address.",
    "m_notify_stopped": "Saved: you get no crash mails.",
    "m_notify_off": "The host sends no crash mails.",
    "m_notify_bad": "That is no choice of the form.",
    "m_notify_no_email": "Crash mails need a mail address, and your sign-in has none.",
}
