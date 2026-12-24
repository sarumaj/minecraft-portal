"""The pages' words in English, German and Polish, chosen by the browser's Accept-Language."""

# pylint: disable=too-many-lines  # the texts, one entry each

from __future__ import annotations

LANGUAGES = ("en", "de", "pl")

# Each text in the three languages; {name}-style fields are filled in escaped (ui.t).
TEXTS: dict[str, tuple[str, str, str]] = {
    # The header and the pages' titles.
    "nav_pack": ("Modpack", "Modpack", "Modpack"),
    "nav_join": ("Join", "Beitreten", "Dołącz"),
    "nav_import": ("Import", "Import", "Import"),
    "pack_title": ("Modpack", "Modpack", "Modpack"),
    "join_title": ("Join the Minecraft server", "Dem Minecraft-Server beitreten", "Dołącz do serwera Minecraft"),
    # The pack page.
    "pack_intro": (
        "The server runs the modpack below. Download it and import it in the Modrinth App (Add an instance,"
        " then Import or From file) to play with the same mods.",
        "Der Server läuft mit dem Modpack unten. Lade es herunter und importiere es in der Modrinth App"
        " (Instanz hinzufügen, dann Importieren oder Aus Datei), um mit denselben Mods zu spielen.",
        "Serwer działa na poniższym modpacku. Pobierz go i zaimportuj w aplikacji Modrinth (Dodaj instancję,"
        " potem Importuj lub Z pliku), aby grać z tymi samymi modami.",
    ),
    "current_heading": ("Current modpack", "Aktuelles Modpack", "Aktualny modpack"),
    "no_current": (
        "The server has no modpack yet.",
        "Der Server hat noch kein Modpack.",
        "Serwer nie ma jeszcze modpacka.",
    ),
    "unknown_current": (
        "Which modpack the server runs is not known yet.",
        "Welches Modpack der Server nutzt, ist noch nicht bekannt.",
        "Nie wiadomo jeszcze, którego modpacka używa serwer.",
    ),
    "download": ("Download", "Herunterladen", "Pobierz"),
    "all_packs": ("Uploaded modpacks", "Hochgeladene Modpacks", "Przesłane modpacki"),
    "no_packs": (
        "No modpack has been uploaded yet.",
        "Noch kein Modpack hochgeladen.",
        "Nie przesłano jeszcze modpacka.",
    ),
    "pack_meta": ("{size}, uploaded {date}", "{size}, hochgeladen {date}", "{size}, przesłano {date}"),
    "badge_current": ("current", "aktuell", "aktualny"),
    "badge_next": ("next", "als Nächstes", "następny"),
    "badge_failed": ("failed", "fehlgeschlagen", "nieudany"),
    "next_hint": (
        "The server switches to the newest modpack a few minutes after its upload, after a backup of the world.",
        "Der Server wechselt einige Minuten nach dem Hochladen zum neuesten Modpack, nach einer Sicherung der Welt.",
        "Serwer przełącza się na najnowszy modpack kilka minut po przesłaniu, po kopii zapasowej świata.",
    ),
    "failed_hint": (
        "The server did not start with the newest modpack; delete it to go back to the one before.",
        "Der Server ist mit dem neuesten Modpack nicht gestartet; lösche es, um zum vorherigen zurückzukehren.",
        "Serwer nie uruchomił się z najnowszym modpackiem; usuń go, aby wrócić do poprzedniego.",
    ),
    "upload_heading": ("Upload a modpack", "Modpack hochladen", "Prześlij modpack"),
    "upload_hint": (
        "A .mrpack file exported from the Modrinth App, at most {size}. The newest upload becomes the server's"
        " modpack a few minutes later; the world is backed up first.",
        "Eine aus der Modrinth App exportierte .mrpack-Datei, höchstens {size}. Das neueste Modpack wird einige"
        " Minuten später das des Servers; die Welt wird vorher gesichert.",
        "Plik .mrpack wyeksportowany z aplikacji Modrinth, najwyżej {size}. Najnowszy modpack zostaje kilka"
        " minut później modpackiem serwera; świat jest najpierw zabezpieczany.",
    ),
    "file_label": ("Modpack file (.mrpack)", "Modpack-Datei (.mrpack)", "Plik modpacka (.mrpack)"),
    "upload_button": ("Upload", "Hochladen", "Prześlij"),
    "delete": ("Delete", "Löschen", "Usuń"),
    "delete_confirm": ("Delete for good", "Endgültig löschen", "Usuń na stałe"),
    # The world import page (maintainers).
    "import_title": ("Import a world", "Eine Welt importieren", "Import świata"),
    "import_intro": (
        "Bring a world from another Minecraft Java server here: its folder or its backup as a .zip or .tar.gz"
        " file. Within a few minutes the server checks the archive, backs the current world up, stops, puts the"
        " imported world in place and starts again; if it does not start, the world before comes back. The"
        " whitelist and the operators stay ours.",
        "Hol eine Welt von einem anderen Minecraft-Java-Server hierher: ihren Ordner oder ihre Sicherung als"
        " .zip- oder .tar.gz-Datei. Innerhalb weniger Minuten prüft der Server das Archiv, sichert die jetzige"
        " Welt, hält an, setzt die importierte Welt ein und startet wieder; startet er nicht, kommt die Welt von"
        " vorher zurück. Whitelist und Operatoren bleiben unsere.",
        "Przenieś tutaj świat z innego serwera Minecraft Java: jego folder lub kopię zapasową jako plik .zip lub"
        " .tar.gz. W ciągu kilku minut serwer sprawdza archiwum, zabezpiecza obecny świat, zatrzymuje się,"
        " wstawia zaimportowany świat i uruchamia się ponownie; jeśli się nie uruchomi, wraca poprzedni świat."
        " Biała lista i operatorzy pozostają nasi.",
    ),
    "import_upload_heading": ("Upload a world", "Welt hochladen", "Prześlij świat"),
    "import_hint": (
        "A .zip, .tar.gz or .tgz file of at most {size}, with the world folder (the one with level.dat) at its"
        " top or one folder down, as hosts' backups have it. Players on the server are disconnected for the"
        " switch.",
        "Eine .zip-, .tar.gz- oder .tgz-Datei von höchstens {size}, mit dem Weltordner (dem mit level.dat)"
        " ganz oben oder einen Ordner tiefer, wie Sicherungen von Hostern es haben. Spieler auf dem Server"
        " werden für den Wechsel getrennt.",
        "Plik .zip, .tar.gz lub .tgz o rozmiarze najwyżej {size}, z folderem świata (tym z level.dat) na"
        " samej górze lub jeden folder niżej, jak w kopiach zapasowych hostingów. Gracze na serwerze zostaną"
        " rozłączeni na czas zmiany.",
    ),
    "import_parts": ("What to bring", "Was mitkommt", "Co przenieść"),
    "part_map": ("The map (always)", "Die Karte (immer)", "Mapa (zawsze)"),
    "part_players": (
        "Players' data: inventories, positions, advancements, statistics",
        "Spielerdaten: Inventare, Positionen, Fortschritte, Statistiken",
        "Dane graczy: ekwipunek, pozycje, postępy, statystyki",
    ),
    "part_dimensions": ("The Nether and the End", "Nether und End", "Nether i End"),
    "part_mods": (
        "Mods' world data (e.g. JourneyMap's)",
        "Weltdaten der Mods (z. B. von JourneyMap)",
        "Dane świata modów (np. JourneyMap)",
    ),
    "part_settings": (
        "Settings: game rules and the old server's difficulty, game mode and the like (server.properties)",
        "Einstellungen: Spielregeln und Schwierigkeit, Spielmodus u. Ä. des alten Servers (server.properties)",
        "Ustawienia: zasady gry oraz poziom trudności, tryb gry itp. starego serwera (server.properties)",
    ),
    "import_player_label": (
        "Your Minecraft name, for a singleplayer world or a Realm (optional)",
        "Dein Minecraft-Name, für eine Einzelspielerwelt oder ein Realm (optional)",
        "Twoja nazwa Minecraft, dla świata jednoosobowego lub Realmu (opcjonalnie)",
    ),
    "import_player_hint": (
        "A singleplayer world or a Realm's backup keeps its owner's inventory and position apart: with players"
        " chosen, they become this account's. Bedrock worlds cannot be imported: convert them to Java first"
        " (e.g. with Chunker).",
        "Eine Einzelspielerwelt oder die Sicherung eines Realms hält Inventar und Position ihres Besitzers"
        " gesondert: mit Spielerdaten gehören sie dann diesem Konto. Bedrock-Welten lassen sich nicht"
        " importieren: wandle sie zuerst in Java um (z. B. mit Chunker).",
        "Świat jednoosobowy lub kopia Realmu przechowuje ekwipunek i pozycję właściciela osobno: przy"
        " wybranych danych graczy staną się one danymi tego konta. Światów Bedrock nie można importować:"
        " najpierw przekonwertuj je na Javę (np. programem Chunker).",
    ),
    "import_file_label": (
        "Archive (.zip, .tar.gz)",
        "Archiv (.zip, .tar.gz)",
        "Archiwum (.zip, .tar.gz)",
    ),
    "import_button": ("Upload and import", "Hochladen und importieren", "Prześlij i zaimportuj"),
    "imports_heading": ("Imports", "Importe", "Importy"),
    "no_imports": (
        "No world has been imported yet.",
        "Noch keine Welt importiert.",
        "Nie zaimportowano jeszcze świata.",
    ),
    "import_meta": (
        "{size}, uploaded by {user}, {date}",
        "{size}, hochgeladen von {user}, {date}",
        "{size}, przesłał(a) {user}, {date}",
    ),
    "import_brings": ("Brings:", "Bringt mit:", "Przenosi:"),
    "short_map": ("map", "Karte", "mapa"),
    "short_players": ("players", "Spieler", "gracze"),
    "short_dimensions": ("Nether and End", "Nether und End", "Nether i End"),
    "short_mods": ("mods' data", "Daten der Mods", "dane modów"),
    "short_settings": ("settings", "Einstellungen", "ustawienia"),
    "import_state_queued": ("waiting", "wartet", "czeka"),
    "import_state_running": ("running", "läuft", "trwa"),
    "import_state_done": ("done", "fertig", "gotowe"),
    "import_state_failed": ("failed", "fehlgeschlagen", "nieudany"),
    "import_state_cancelled": ("cancelled", "abgebrochen", "anulowany"),
    "import_cancel": ("Cancel", "Abbrechen", "Anuluj"),
    "import_cancel_confirm": ("Cancel this import", "Diesen Import abbrechen", "Anuluj ten import"),
    "import_cancel_asked": (
        "Cancelled; the server passes over it.",
        "Abgebrochen; der Server übergeht ihn.",
        "Anulowano; serwer go pominie.",
    ),
    # The host's messages on an import (its status file).
    "is_waiting": (
        "Waiting for the server to take it (a few minutes).",
        "Wartet darauf, dass der Server ihn übernimmt (einige Minuten).",
        "Czeka, aż serwer go przejmie (kilka minut).",
    ),
    "is_running": (
        "Under way: checking, backing up, switching. The server is away for a while.",
        "Läuft: prüfen, sichern, wechseln. Der Server ist eine Weile weg.",
        "W toku: sprawdzanie, kopia zapasowa, zmiana. Serwer jest przez chwilę niedostępny.",
    ),
    "is_done": (
        "The server runs the imported world.",
        "Der Server läuft mit der importierten Welt.",
        "Serwer działa na zaimportowanym świecie.",
    ),
    "is_cancelled": ("Cancelled before it began.", "Abgebrochen, bevor er begann.", "Anulowano przed rozpoczęciem."),
    "is_bad_request": (
        "The import's request could not be read; upload it again.",
        "Die Anfrage des Imports war nicht lesbar; lade ihn noch einmal hoch.",
        "Nie można odczytać zgłoszenia importu; prześlij go ponownie.",
    ),
    "is_bad_archive": (
        "The file is no readable .zip or .tar.gz archive.",
        "Die Datei ist kein lesbares .zip- oder .tar.gz-Archiv.",
        "Plik nie jest czytelnym archiwum .zip ani .tar.gz.",
    ),
    "is_unsafe_archive": (
        "The archive holds links, special files or paths outside of itself; it was not unpacked.",
        "Das Archiv enthält Links, besondere Dateien oder Pfade außerhalb seiner selbst; es wurde nicht entpackt.",
        "Archiwum zawiera dowiązania, pliki specjalne lub ścieżki poza sobą; nie zostało rozpakowane.",
    ),
    "is_too_large": (
        "Unpacked, the archive would be too large (or holds too many files); it was not unpacked.",
        "Entpackt wäre das Archiv zu groß (oder hat zu viele Dateien); es wurde nicht entpackt.",
        "Po rozpakowaniu archiwum byłoby za duże (lub ma za dużo plików); nie zostało rozpakowane.",
    ),
    "is_no_world": (
        "No world in the archive: no folder with level.dat and region/ at its top or one or two folders down.",
        "Keine Welt im Archiv: kein Ordner mit level.dat und region/ ganz oben oder ein, zwei Ordner tiefer.",
        "Brak świata w archiwum: nie ma folderu z level.dat i region/ na górze ani jeden lub dwa foldery niżej.",
    ),
    "is_ambiguous_world": (
        "The archive holds more than one world; upload one alone.",
        "Das Archiv enthält mehr als eine Welt; lade nur eine hoch.",
        "Archiwum zawiera więcej niż jeden świat; prześlij tylko jeden.",
    ),
    "is_too_new": (
        "The world is from a newer Minecraft than the server's; update the modpack first.",
        "Die Welt stammt aus einem neueren Minecraft als dem des Servers; aktualisiere zuerst das Modpack.",
        "Świat pochodzi z nowszego Minecrafta niż serwerowy; najpierw zaktualizuj modpack.",
    ),
    "is_unknown_version": (
        "The world's or the server's Minecraft version could not be read; tell an administrator.",
        "Die Minecraft-Version der Welt oder des Servers war nicht lesbar; sag einem Administrator Bescheid.",
        "Nie można odczytać wersji Minecrafta świata lub serwera; powiadom administratora.",
    ),
    "is_no_space": (
        "There is not enough space on the server's disk for the import and a backup; tell an administrator.",
        "Auf der Festplatte des Servers ist nicht genug Platz für den Import und eine Sicherung; sag einem"
        " Administrator Bescheid.",
        "Na dysku serwera brakuje miejsca na import i kopię zapasową; powiadom administratora.",
    ),
    "is_unhealthy": (
        "The server did not start with the imported world; the world before is back.",
        "Der Server ist mit der importierten Welt nicht gestartet; die Welt von vorher ist zurück.",
        "Serwer nie uruchomił się z zaimportowanym światem; poprzedni świat wrócił.",
    ),
    "is_rollback_failed": (
        "The import failed and the world before did not come back by itself; tell an administrator now.",
        "Der Import schlug fehl und die Welt von vorher kam nicht von selbst zurück; sag sofort einem"
        " Administrator Bescheid.",
        "Import się nie powiódł, a poprzedni świat nie wrócił sam; natychmiast powiadom administratora.",
    ),
    "is_error": (
        "The import failed; the world before stays. Tell an administrator.",
        "Der Import schlug fehl; die Welt von vorher bleibt. Sag einem Administrator Bescheid.",
        "Import się nie powiódł; poprzedni świat pozostaje. Powiadom administratora.",
    ),
    "is_bedrock_world": (
        "That is a Bedrock world; only Java worlds can be imported. Convert it to Java first (e.g. with Chunker)"
        " and upload the result.",
        "Das ist eine Bedrock-Welt; nur Java-Welten lassen sich importieren. Wandle sie zuerst in Java um (z. B."
        " mit Chunker) und lade das Ergebnis hoch.",
        "To świat Bedrock; importować można tylko światy Java. Najpierw przekonwertuj go na Javę (np. programem"
        " Chunker) i prześlij wynik.",
    ),
    "is_unknown": ("No details.", "Keine Einzelheiten.", "Brak szczegółów."),
    # The host's notes on an import.
    "in_offline_players": (
        "The old server ran in offline mode: its players' data does not match their accounts here and was left out.",
        "Der alte Server lief im Offline-Modus: die Daten seiner Spieler passen nicht zu ihren Konten hier und"
        " wurden weggelassen.",
        "Stary serwer działał w trybie offline: dane jego graczy nie pasują do ich kont tutaj i zostały pominięte.",
    ),
    "in_no_players": (
        "The archive had no players' data.",
        "Das Archiv hatte keine Spielerdaten.",
        "Archiwum nie miało danych graczy.",
    ),
    "in_no_dimensions": (
        "The archive had no Nether or End; the server makes them anew.",
        "Das Archiv hatte weder Nether noch End; der Server erzeugt sie neu.",
        "Archiwum nie miało Netheru ani Endu; serwer utworzy je od nowa.",
    ),
    "in_no_mods": (
        "The archive had no mods' data.",
        "Das Archiv hatte keine Daten von Mods.",
        "Archiwum nie miało danych modów.",
    ),
    "in_settings_applied": (
        "The old server's settings (server.properties) apply where our server's own do not set them.",
        "Die Einstellungen des alten Servers (server.properties) gelten, wo unser Server sie nicht selbst festlegt.",
        "Ustawienia starego serwera (server.properties) obowiązują tam, gdzie nasz serwer nie ustala ich sam.",
    ),
    "in_no_settings": (
        "The archive had no server.properties; the world's game rules came along.",
        "Das Archiv hatte keine server.properties; die Spielregeln der Welt kamen mit.",
        "Archiwum nie miało server.properties; zasady gry świata zostały przeniesione.",
    ),
    "in_gamerules_kept": (
        "Our game rules were set on the imported world.",
        "Unsere Spielregeln wurden auf die importierte Welt gesetzt.",
        "Nasze zasady gry ustawiono w zaimportowanym świecie.",
    ),
    "in_not_started": (
        "The server has no modpack yet: the world is in place unchecked and starts with the first modpack.",
        "Der Server hat noch kein Modpack: die Welt ist ungeprüft eingesetzt und startet mit dem ersten Modpack.",
        "Serwer nie ma jeszcze modpacka: świat wstawiono bez sprawdzenia i uruchomi się z pierwszym modpackiem.",
    ),
    "in_player_written": (
        "The world's own player (its owner's inventory and position) belongs to the account named.",
        "Der eigene Spieler der Welt (Inventar und Position ihres Besitzers) gehört dem genannten Konto.",
        "Własny gracz świata (ekwipunek i pozycja właściciela) należy do podanego konta.",
    ),
    "in_player_pending": (
        "The account named is not known yet; the world's own player is given to it once it is.",
        "Das genannte Konto ist noch nicht bekannt; der eigene Spieler der Welt geht an es, sobald es das ist.",
        "Podane konto nie jest jeszcze znane; własny gracz świata zostanie mu przypisany, gdy będzie.",
    ),
    "in_player_unassigned": (
        "The world's own player was left out: no Minecraft name was given for it.",
        "Der eigene Spieler der Welt wurde weggelassen: es wurde kein Minecraft-Name dafür angegeben.",
        "Własnego gracza świata pominięto: nie podano dla niego nazwy Minecraft.",
    ),
    "in_gamerules_partial": (
        "Some of our game rules could not be set on the imported world.",
        "Einige unserer Spielregeln ließen sich auf der importierten Welt nicht setzen.",
        "Części naszych zasad gry nie udało się ustawić w zaimportowanym świecie.",
    ),
    # The join page.
    "join_intro": (
        "Ask for a Minecraft (Java Edition) name to be let in on the family's server. A maintainer decides;"
        " once approved, the name can join at once.",
        "Bitte darum, einen Minecraft-Namen (Java Edition) auf den Server der Familie zu lassen. Ein Maintainer"
        " entscheidet; nach der Freigabe kann der Name sofort beitreten.",
        "Poproś o wpuszczenie nazwy Minecraft (Java Edition) na serwer rodziny. Decyduje opiekun; po"
        " zatwierdzeniu nazwa może od razu dołączyć.",
    ),
    "for_me": ("For me", "Für mich", "Dla mnie"),
    "for_friend": ("For a friend", "Für einen Freund", "Dla znajomego"),
    "name_label": ("Minecraft name", "Minecraft-Name", "Nazwa Minecraft"),
    "note_label": (
        "Note, for a friend (who they are)",
        "Notiz, für einen Freund (wer es ist)",
        "Notatka, dla znajomego (kim jest)",
    ),
    "send": ("Send", "Senden", "Wyślij"),
    "your_requests": ("Your requests", "Deine Anfragen", "Twoje prośby"),
    "mine_self": ("for you, asked {date}", "für dich, angefragt {date}", "dla ciebie, wysłano {date}"),
    "mine_friend": (
        "for a friend, asked {date}",
        "für einen Freund, angefragt {date}",
        "dla znajomego, wysłano {date}",
    ),
    "state_pending": ("pending", "offen", "oczekuje"),
    "state_approved": ("approved", "freigegeben", "zatwierdzona"),
    "state_denied": ("denied", "abgelehnt", "odrzucona"),
    "state_removed": ("removed", "entfernt", "usunięta"),
    "maint_intro": (
        "For the maintainers: an approved name joins at once; Remove takes it off the whitelist again."
        " The server's own list is always let in.",
        "Für die Maintainer: ein freigegebener Name kann sofort beitreten; Entfernen nimmt ihn wieder von der"
        " Whitelist. Die eigene Liste des Servers ist immer zugelassen.",
        "Dla opiekunów: zatwierdzona nazwa dołącza od razu; Usuń zdejmuje ją z powrotem z białej listy."
        " Własna lista serwera jest zawsze wpuszczana.",
    ),
    "waiting": ("Waiting for a decision", "Wartet auf Entscheidung", "Czeka na decyzję"),
    "let_in": ("Let in", "Zugelassen", "Wpuszczeni"),
    "recent": (
        "Denied or removed, last {days} days",
        "Abgelehnt oder entfernt, letzte {days} Tage",
        "Odrzucone lub usunięte, ostatnie {days} dni",
    ),
    "nobody_waiting": ("Nobody is waiting.", "Niemand wartet.", "Nikt nie czeka."),
    "nobody_yet": ("Nobody yet.", "Noch niemand.", "Jeszcze nikt."),
    "none": ("None.", "Keine.", "Brak."),
    "who_self": ("asked by {user} for themselves", "angefragt von {user} für sich", "prośba od {user} dla siebie"),
    "who_friend": (
        "asked by {user} for a friend",
        "angefragt von {user} für einen Freund",
        "prośba od {user} dla znajomego",
    ),
    "account": ("account {account}", "Konto {account}", "konto {account}"),
    "last": ("{action} by {user}, {date}", "{action} von {user}, {date}", "{action}: {user}, {date}"),
    "act_requested": ("asked", "angefragt", "wysłano"),
    "act_approve": ("approved", "freigegeben", "zatwierdzono"),
    "act_deny": ("denied", "abgelehnt", "odrzucono"),
    "act_remove": ("removed", "entfernt", "usunięto"),
    "approve": ("Approve", "Freigeben", "Zatwierdź"),
    "deny": ("Deny", "Ablehnen", "Odrzuć"),
    "remove": ("Remove", "Entfernen", "Usuń"),
    # Pages of errors.
    "forbidden": (
        "This page is for the family only.",
        "Diese Seite ist nur für die Familie.",
        "Ta strona jest tylko dla rodziny.",
    ),
    "not_found": ("There is no such page.", "Diese Seite gibt es nicht.", "Nie ma takiej strony."),
    "unreadable": (
        "Something this page needs cannot be read; tell a maintainer.",
        "Etwas, das diese Seite braucht, kann nicht gelesen werden; sag einem Maintainer Bescheid.",
        "Nie można odczytać czegoś, czego potrzebuje ta strona; powiadom opiekuna.",
    ),
    "maintainers_only": (
        "This page is for the maintainers only.",
        "Diese Seite ist nur für die Maintainer.",
        "Ta strona jest tylko dla opiekunów.",
    ),
    "back": ("Back", "Zurück", "Wróć"),
    # The messages after a form (?m=).
    "m_requested": (
        "Thank you: the maintainers have been told and will decide soon.",
        "Danke: die Maintainer wissen Bescheid und entscheiden bald.",
        "Dziękujemy: opiekunowie zostali powiadomieni i wkrótce zdecydują.",
    ),
    "m_decided": ("Saved.", "Gespeichert.", "Zapisano."),
    "m_uploaded": (
        "Uploaded. The server switches to it in a few minutes.",
        "Hochgeladen. Der Server wechselt in einigen Minuten dazu.",
        "Przesłano. Serwer przełączy się na niego za kilka minut.",
    ),
    "m_deleted": ("Deleted.", "Gelöscht.", "Usunięto."),
    "m_name": (
        "That is no Minecraft name: 3 to 16 letters, digits or _.",
        "Das ist kein Minecraft-Name: 3 bis 16 Buchstaben, Ziffern oder _.",
        "To nie jest nazwa Minecraft: od 3 do 16 liter, cyfr lub _.",
    ),
    "m_taken": (
        "That name is already asked for or let in.",
        "Dieser Name ist schon angefragt oder zugelassen.",
        "O tę nazwę już poproszono lub jest wpuszczona.",
    ),
    "m_own": (
        "You have a request of your own waiting already.",
        "Du hast schon eine eigene Anfrage offen.",
        "Masz już oczekującą własną prośbę.",
    ),
    "m_friends": (
        "You have as many requests for friends waiting as you may.",
        "Du hast schon so viele offene Anfragen für Freunde wie erlaubt.",
        "Masz już tyle oczekujących próśb dla znajomych, ile wolno.",
    ),
    "m_day": (
        "That is enough requests for today; try again tomorrow.",
        "Das sind genug Anfragen für heute; versuch es morgen wieder.",
        "To dość próśb na dziś; spróbuj jutro.",
    ),
    "m_note": ("The note is too long.", "Die Notiz ist zu lang.", "Notatka jest za długa."),
    "m_token": (
        "The form had run out; please send it again.",
        "Das Formular war abgelaufen; bitte sende es noch einmal.",
        "Formularz wygasł; wyślij go ponownie.",
    ),
    "m_unknown": ("No such request.", "Diese Anfrage gibt es nicht.", "Nie ma takiej prośby."),
    "m_state": (
        "That request cannot be changed that way.",
        "Diese Anfrage kann so nicht geändert werden.",
        "Tej prośby nie można tak zmienić.",
    ),
    "m_changed": (
        "That request changed meanwhile; look at it again.",
        "Diese Anfrage hat sich inzwischen geändert; sieh sie dir noch einmal an.",
        "Ta prośba w międzyczasie się zmieniła; spójrz na nią ponownie.",
    ),
    "m_full": (
        "The list of requests is full; tell a maintainer.",
        "Die Liste der Anfragen ist voll; sag einem Maintainer Bescheid.",
        "Lista próśb jest pełna; powiadom opiekuna.",
    ),
    "m_user": (
        "Your account name cannot be used here; tell a maintainer.",
        "Dein Kontoname kann hier nicht verwendet werden; sag einem Maintainer Bescheid.",
        "Nazwy twojego konta nie można tu użyć; powiadom opiekuna.",
    ),
    "m_large": ("The file is too large.", "Die Datei ist zu groß.", "Plik jest za duży."),
    "m_space": (
        "There is not enough space for the file; tell a maintainer.",
        "Für die Datei ist nicht genug Platz; sag einem Maintainer Bescheid.",
        "Brak miejsca na plik; powiadom opiekuna.",
    ),
    "m_zip": (
        "That is no modpack: the file is no .mrpack (zip) file.",
        "Das ist kein Modpack: die Datei ist keine .mrpack-Datei (zip).",
        "To nie jest modpack: plik nie jest plikiem .mrpack (zip).",
    ),
    "m_index": (
        "That is no Minecraft modpack: modrinth.index.json is missing or wrong.",
        "Das ist kein Minecraft-Modpack: modrinth.index.json fehlt oder ist falsch.",
        "To nie jest modpack Minecraft: brakuje modrinth.index.json lub jest błędny.",
    ),
    "m_traversal": (
        "The modpack names a file outside of itself.",
        "Das Modpack nennt eine Datei außerhalb seiner selbst.",
        "Modpack wskazuje plik poza sobą.",
    ),
    "m_exists": (
        "A modpack of that name is there already; rename the file or delete the old one.",
        "Ein Modpack mit diesem Namen gibt es schon; benenne die Datei um oder lösche das alte.",
        "Modpack o tej nazwie już istnieje; zmień nazwę pliku lub usuń stary.",
    ),
    "m_filename": (
        "The file's name: letters, digits, spaces, . _ + - and ending in .mrpack.",
        "Der Dateiname: Buchstaben, Ziffern, Leerzeichen, . _ + - und am Ende .mrpack.",
        "Nazwa pliku: litery, cyfry, spacje, . _ + - i na końcu .mrpack.",
    ),
    "m_busy": (
        "Another upload is under way; try again when it is done.",
        "Ein anderes Hochladen läuft gerade; versuch es danach noch einmal.",
        "Trwa inne przesyłanie; spróbuj ponownie, gdy się skończy.",
    ),
    "m_nofile": ("Choose a .mrpack file first.", "Wähle zuerst eine .mrpack-Datei.", "Najpierw wybierz plik .mrpack."),
    "m_missing": ("There is no such modpack.", "Dieses Modpack gibt es nicht.", "Nie ma takiego modpacka."),
    "m_current": (
        "The server runs that modpack; it cannot be deleted.",
        "Der Server nutzt dieses Modpack; es kann nicht gelöscht werden.",
        "Serwer używa tego modpacka; nie można go usunąć.",
    ),
    "m_nocurrent": (
        "Which modpack the server runs is not known yet; try again in a few minutes.",
        "Welches Modpack der Server nutzt, ist noch nicht bekannt; versuch es in einigen Minuten wieder.",
        "Nie wiadomo jeszcze, którego modpacka używa serwer; spróbuj za kilka minut.",
    ),
    "m_broken": (
        "The upload broke off; please try again.",
        "Das Hochladen brach ab; bitte versuch es noch einmal.",
        "Przesyłanie zostało przerwane; spróbuj ponownie.",
    ),
    "m_import_uploaded": (
        "Uploaded. The server takes it within a few minutes; its state shows below.",
        "Hochgeladen. Der Server übernimmt ihn in einigen Minuten; sein Stand steht unten.",
        "Przesłano. Serwer przejmie go w ciągu kilku minut; jego stan widać poniżej.",
    ),
    "m_import_cancelled": (
        "Cancelled, unless the server had just begun it; its state shows below.",
        "Abgebrochen, außer der Server hatte gerade damit begonnen; sein Stand steht unten.",
        "Anulowano, chyba że serwer właśnie go rozpoczął; jego stan widać poniżej.",
    ),
    "m_import_notqueued": (
        "That import no longer waits; it cannot be cancelled.",
        "Dieser Import wartet nicht mehr; er kann nicht abgebrochen werden.",
        "Ten import już nie czeka; nie można go anulować.",
    ),
    "m_import_missing": ("There is no such import.", "Diesen Import gibt es nicht.", "Nie ma takiego importu."),
    "m_import_archive": (
        "That is no .zip or .tar.gz archive, or not the kind its name says.",
        "Das ist kein .zip- oder .tar.gz-Archiv, oder nicht die Art, die sein Name sagt.",
        "To nie jest archiwum .zip ani .tar.gz albo nie tego rodzaju, jaki wskazuje nazwa.",
    ),
    "m_import_filename": (
        "The file's name: letters, digits, spaces, . _ + - ( ) and ending in .zip, .tar.gz or .tgz.",
        "Der Dateiname: Buchstaben, Ziffern, Leerzeichen, . _ + - ( ) und am Ende .zip, .tar.gz oder .tgz.",
        "Nazwa pliku: litery, cyfry, spacje, . _ + - ( ) i na końcu .zip, .tar.gz lub .tgz.",
    ),
    "m_import_nofile": (
        "Choose a .zip or .tar.gz file first.",
        "Wähle zuerst eine .zip- oder .tar.gz-Datei.",
        "Najpierw wybierz plik .zip lub .tar.gz.",
    ),
    "m_import_player": (
        "That is no Minecraft name: 3 to 16 letters, digits or _.",
        "Das ist kein Minecraft-Name: 3 bis 16 Buchstaben, Ziffern oder _.",
        "To nie jest nazwa Minecraft: od 3 do 16 liter, cyfr lub _.",
    ),
    "m_import_waiting": (
        "Enough imports are waiting already; try again when they are done.",
        "Es warten schon genug Importe; versuch es wieder, wenn sie fertig sind.",
        "Czeka już dość importów; spróbuj ponownie, gdy się zakończą.",
    ),
    # The server page.
    "nav_server": ("Server", "Server", "Serwer"),
    "nav_backups": ("Backups", "Sicherungen", "Kopie"),
    "server_title": ("The server", "Der Server", "Serwer"),
    "server_state_online": ("online", "online", "działa"),
    "server_state_starting": ("starting", "startet", "uruchamia się"),
    "server_state_sleeping": ("sleeping", "schläft", "śpi"),
    "server_state_stopped": ("stopped", "angehalten", "zatrzymany"),
    "server_state_failed": ("failed", "gestört", "awaria"),
    "server_state_busy": ("being changed", "wird geändert", "w trakcie zmian"),
    "server_state_unknown": ("not known", "unbekannt", "nieznany"),
    "server_is_online": (
        "The server runs: join it in the Modrinth App.",
        "Der Server läuft: tritt ihm in der Modrinth App bei.",
        "Serwer działa: dołącz do niego w aplikacji Modrinth.",
    ),
    "server_is_starting": (
        "The server is starting; it takes a few minutes.",
        "Der Server startet; das dauert einige Minuten.",
        "Serwer się uruchamia; to potrwa kilka minut.",
    ),
    "server_is_sleeping": (
        "The server sleeps, as nobody was playing. Wake it up below; it takes a few minutes.",
        "Der Server schläft, weil niemand gespielt hat. Weck ihn unten auf; das dauert einige Minuten.",
        "Serwer śpi, bo nikt nie grał. Obudź go poniżej; to potrwa kilka minut.",
    ),
    "server_is_stopped": (
        "The server is stopped. Start it below; it takes a few minutes.",
        "Der Server ist angehalten. Starte ihn unten; das dauert einige Minuten.",
        "Serwer jest zatrzymany. Uruchom go poniżej; to potrwa kilka minut.",
    ),
    "server_is_failed": (
        "The server does not run as it should. Try starting it; if that does not help, tell a maintainer.",
        "Der Server läuft nicht, wie er soll. Versuch ihn zu starten; hilft das nicht, sag einem Maintainer"
        " Bescheid.",
        "Serwer nie działa tak, jak powinien. Spróbuj go uruchomić; jeśli to nie pomoże, powiadom opiekuna.",
    ),
    "server_is_busy": (
        "The server is being switched, backed up or restored; it comes back by itself.",
        "Der Server wird gerade umgestellt, gesichert oder wiederhergestellt; er kommt von selbst zurück.",
        "Serwer jest właśnie przełączany, zabezpieczany lub przywracany; wróci sam.",
    ),
    "server_is_unknown": (
        "The server's state is not known yet; look again in a minute.",
        "Der Stand des Servers ist noch nicht bekannt; schau in einer Minute wieder.",
        "Stan serwera nie jest jeszcze znany; zajrzyj za minutę.",
    ),
    "server_players": (
        "{online} of {most} players online",
        "{online} von {most} Spielern online",
        "Graczy online: {online} z {most}",
    ),
    "server_version": ("Minecraft {version}", "Minecraft {version}", "Minecraft {version}"),
    "server_pack": ("Modpack: {pack}", "Modpack: {pack}", "Modpack: {pack}"),
    "server_sleeps": (
        "It goes to sleep after {minutes} minutes without players.",
        "Er schläft nach {minutes} Minuten ohne Spieler ein.",
        "Zasypia po {minutes} minutach bez graczy.",
    ),
    "server_updated": ("As of {date}.", "Stand {date}.", "Stan na {date}."),
    "server_updated_old": (
        "As of {date}: the state has not been updated since; tell a maintainer if that stays so.",
        "Stand {date}: seitdem nicht mehr aktualisiert; sag einem Maintainer Bescheid, wenn das so bleibt.",
        "Stan na {date}: od tego czasu nie był aktualizowany; powiadom opiekuna, jeśli tak zostanie.",
    ),
    "server_start": ("Start the server", "Server starten", "Uruchom serwer"),
    "server_restart": ("Restart", "Neu starten", "Uruchom ponownie"),
    "server_restart_confirm": ("Restart the server now", "Server jetzt neu starten", "Uruchom serwer ponownie teraz"),
    "server_stop": ("Stop", "Anhalten", "Zatrzymaj"),
    "server_stop_confirm": ("Stop the server now", "Server jetzt anhalten", "Zatrzymaj serwer teraz"),
    "server_stop_hint": (
        "The players online are told in the game first and the world is saved; anyone of the family can"
        " start a stopped server again.",
        "Die Spieler online erfahren es vorher im Spiel, und die Welt wird gesichert; jeder aus der Familie"
        " kann einen angehaltenen Server wieder starten.",
        "Gracze online dowiedzą się o tym najpierw w grze, a świat zostanie zapisany; każdy z rodziny może"
        " ponownie uruchomić zatrzymany serwer.",
    ),
    "requests_heading": ("Recent actions", "Letzte Aktionen", "Ostatnie działania"),
    "no_requests": ("Nothing yet.", "Noch nichts.", "Jeszcze nic."),
    "request_meta": ("by {user}, {date}", "von {user}, {date}", "przez {user}, {date}"),
    "request_state_queued": ("waiting", "wartet", "czeka"),
    "request_state_running": ("running", "läuft", "trwa"),
    "request_state_done": ("done", "fertig", "gotowe"),
    "request_state_failed": ("failed", "fehlgeschlagen", "nieudane"),
    "action_start": ("Start", "Start", "Uruchomienie"),
    "action_stop": ("Stop", "Anhalten", "Zatrzymanie"),
    "action_restart": ("Restart", "Neustart", "Ponowne uruchomienie"),
    "action_backup": ("Backup", "Sicherung", "Kopia zapasowa"),
    "action_restore": ("Restore", "Wiederherstellung", "Przywrócenie"),
    "action_op": ("Operator rights given", "Operatorrechte gegeben", "Nadanie uprawnień operatora"),
    "action_deop": ("Operator rights taken", "Operatorrechte entzogen", "Odebranie uprawnień operatora"),
    "action_kick": ("Kick", "Hinauswurf", "Wyrzucenie"),
    "action_ban": ("Ban", "Sperre", "Blokada"),
    "action_pardon": ("Ban lifted", "Sperre aufgehoben", "Zdjęcie blokady"),
    "action_settings": ("Settings", "Einstellungen", "Ustawienia"),
    # The host's messages on a request (its status file).
    "ctl_waiting": (
        "Waiting for the server to take it.",
        "Wartet darauf, dass der Server es übernimmt.",
        "Czeka, aż serwer to przejmie.",
    ),
    "ctl_running": ("Under way.", "Läuft gerade.", "W toku."),
    "ctl_done": ("Done.", "Erledigt.", "Zrobione."),
    "ctl_next_start": (
        "Saved; it applies at the server's next start.",
        "Gespeichert; es gilt ab dem nächsten Start des Servers.",
        "Zapisano; obowiązuje od następnego uruchomienia serwera.",
    ),
    "ctl_already_running": ("The server runs already.", "Der Server läuft schon.", "Serwer już działa."),
    "ctl_not_running": (
        "The server does not run; start it first.",
        "Der Server läuft nicht; starte ihn zuerst.",
        "Serwer nie działa; najpierw go uruchom.",
    ),
    "ctl_rate_limited": (
        "The server was started often lately; try again later.",
        "Der Server wurde zuletzt oft gestartet; versuch es später wieder.",
        "Serwer był ostatnio często uruchamiany; spróbuj później.",
    ),
    "ctl_no_pack": (
        "The server has no modpack yet: it cannot start.",
        "Der Server hat noch kein Modpack: er kann nicht starten.",
        "Serwer nie ma jeszcze modpacka: nie może się uruchomić.",
    ),
    "ctl_start_failed": (
        "The server did not start as it should; tell a maintainer.",
        "Der Server ist nicht richtig gestartet; sag einem Maintainer Bescheid.",
        "Serwer nie uruchomił się poprawnie; powiadom opiekuna.",
    ),
    "ctl_stop_failed": (
        "The server could not be stopped; tell an administrator.",
        "Der Server ließ sich nicht anhalten; sag einem Administrator Bescheid.",
        "Nie udało się zatrzymać serwera; powiadom administratora.",
    ),
    "ctl_unknown_backup": (
        "There is no such backup.",
        "Diese Sicherung gibt es nicht.",
        "Nie ma takiej kopii zapasowej.",
    ),
    "ctl_bad_backup": (
        "That backup cannot be restored: it is no world the server can take.",
        "Diese Sicherung lässt sich nicht wiederherstellen: sie ist keine Welt, die der Server nehmen kann.",
        "Tej kopii nie można przywrócić: nie jest światem, który serwer może przyjąć.",
    ),
    "ctl_too_new": (
        "That backup's world is of a newer Minecraft than the modpack's; switch the modpack first.",
        "Die Welt dieser Sicherung ist von einem neueren Minecraft als das Modpack; wechsle zuerst das Modpack.",
        "Świat tej kopii pochodzi z nowszego Minecrafta niż modpack; najpierw zmień modpack.",
    ),
    "ctl_no_space": (
        "There is not enough space on the server's disk; tell an administrator.",
        "Auf der Platte des Servers ist nicht genug Platz; sag einem Administrator Bescheid.",
        "Na dysku serwera brakuje miejsca; powiadom administratora.",
    ),
    "ctl_unhealthy": (
        "The server did not start with that backup; the world before is back.",
        "Der Server ist mit dieser Sicherung nicht gestartet; die Welt von vorher ist zurück.",
        "Serwer nie uruchomił się z tą kopią; poprzedni świat wrócił.",
    ),
    "ctl_rollback_failed": (
        "The restore failed and the world before did not come back by itself; tell an administrator now.",
        "Die Wiederherstellung schlug fehl und die Welt von vorher kam nicht von selbst zurück; sag sofort"
        " einem Administrator Bescheid.",
        "Przywracanie nie powiodło się, a poprzedni świat nie wrócił sam; natychmiast powiadom administratora.",
    ),
    "ctl_locked": (
        "The administrator sets that in the server's configuration; it stays as it is.",
        "Das legt der Administrator in der Konfiguration des Servers fest; es bleibt, wie es ist.",
        "To ustawia administrator w konfiguracji serwera; zostaje bez zmian.",
    ),
    "ctl_inventory_op": (
        "The administrator gives that player operator rights; they stay.",
        "Der Administrator gibt diesem Spieler Operatorrechte; sie bleiben.",
        "Administrator nadaje temu graczowi uprawnienia operatora; zostają.",
    ),
    "ctl_bad_request": (
        "The request could not be read; send it again.",
        "Die Anfrage konnte nicht gelesen werden; sende sie noch einmal.",
        "Nie można odczytać żądania; wyślij je ponownie.",
    ),
    "ctl_error": (
        "It failed; tell an administrator.",
        "Es schlug fehl; sag einem Administrator Bescheid.",
        "Nie powiodło się; powiadom administratora.",
    ),
    # The players and the settings (maintainers).
    "players_heading": ("Players", "Spieler", "Gracze"),
    "players_hint": (
        "Who may join at all is decided on the Join page. Operators may use the game's commands; a ban keeps"
        " a player out until it is lifted.",
        "Wer überhaupt beitreten darf, wird auf der Seite Beitreten entschieden. Operatoren dürfen die Befehle"
        " des Spiels nutzen; eine Sperre hält einen Spieler fern, bis sie aufgehoben wird.",
        "O tym, kto w ogóle może dołączyć, decyduje się na stronie Dołącz. Operatorzy mogą używać poleceń gry;"
        " blokada trzyma gracza z dala, dopóki nie zostanie zdjęta.",
    ),
    "nobody_online": ("Nobody is online.", "Niemand ist online.", "Nikt nie jest online."),
    "player_kick": ("Kick", "Hinauswerfen", "Wyrzuć"),
    "player_op": ("Make operator", "Zum Operator machen", "Nadaj operatora"),
    "player_deop": ("Take operator rights", "Operatorrechte entziehen", "Odbierz operatora"),
    "player_ban": ("Ban", "Sperren", "Zablokuj"),
    "player_ban_confirm": ("Ban this player", "Diesen Spieler sperren", "Zablokuj tego gracza"),
    "player_pardon": ("Lift the ban", "Sperre aufheben", "Zdejmij blokadę"),
    "ops_heading": ("Operators", "Operatoren", "Operatorzy"),
    "op_inventory": (
        "set by the administrator",
        "vom Administrator festgelegt",
        "ustawione przez administratora",
    ),
    "bans_heading": ("Banned", "Gesperrt", "Zablokowani"),
    "nobody_banned": ("Nobody is banned.", "Niemand ist gesperrt.", "Nikt nie jest zablokowany."),
    "settings_heading": ("Settings", "Einstellungen", "Ustawienia"),
    "settings_hint": (
        "The difficulty and the default game mode apply at once; the others at the server's next restart."
        " What the administrator sets cannot be changed here.",
        "Schwierigkeit und Standard-Spielmodus gelten sofort, die anderen ab dem nächsten Neustart des"
        " Servers. Was der Administrator festlegt, lässt sich hier nicht ändern.",
        "Poziom trudności i domyślny tryb gry obowiązują od razu, pozostałe od następnego ponownego"
        " uruchomienia serwera. Tego, co ustawia administrator, nie można tu zmienić.",
    ),
    "settings_pending": (
        "Changed settings apply at the next restart",
        "Geänderte Einstellungen gelten ab dem nächsten Neustart",
        "Zmienione ustawienia obowiązują od następnego uruchomienia",
    ),
    "setting_difficulty": ("Difficulty", "Schwierigkeit", "Poziom trudności"),
    "setting_gamemode": ("Default game mode", "Standard-Spielmodus", "Domyślny tryb gry"),
    "setting_pvp": (
        "Players can hurt each other (PvP)",
        "Spieler können einander verletzen (PvP)",
        "Gracze mogą się nawzajem ranić (PvP)",
    ),
    "setting_view_distance": ("View distance (chunks)", "Sichtweite (Chunks)", "Zasięg widzenia (chunki)"),
    "setting_simulation_distance": (
        "Simulation distance (chunks)",
        "Simulationsdistanz (Chunks)",
        "Zasięg symulacji (chunki)",
    ),
    "setting_max_players": ("Most players at once", "Höchstens Spieler gleichzeitig", "Najwięcej graczy naraz"),
    "setting_unknown": ("(not known)", "(unbekannt)", "(nieznane)"),
    "setting_locked": (
        "Set by the administrator.",
        "Vom Administrator festgelegt.",
        "Ustawione przez administratora.",
    ),
    "setting_now": ("Applies at once.", "Gilt sofort.", "Obowiązuje od razu."),
    "setting_next_start": (
        "Applies at the next restart.",
        "Gilt ab dem nächsten Neustart.",
        "Obowiązuje od następnego uruchomienia.",
    ),
    "value_peaceful": ("peaceful", "friedlich", "pokojowy"),
    "value_easy": ("easy", "einfach", "łatwy"),
    "value_normal": ("normal", "normal", "normalny"),
    "value_hard": ("hard", "schwer", "trudny"),
    "value_survival": ("survival", "Überleben", "przetrwanie"),
    "value_creative": ("creative", "Kreativ", "kreatywny"),
    "value_adventure": ("adventure", "Abenteuer", "przygoda"),
    "value_true": ("yes", "ja", "tak"),
    "value_false": ("no", "nein", "nie"),
    "settings_button": ("Save the settings", "Einstellungen speichern", "Zapisz ustawienia"),
    # The backups page (maintainers).
    "backups_title": ("World backups", "Sicherungen der Welt", "Kopie zapasowe świata"),
    "backups_intro": (
        "The world is backed up before every modpack switch, import and restore, and whenever you back it up"
        " here. A restore backs the world as it is up first, then puts the backup in place and starts the"
        " server; if it does not start, the world before comes back. The modpack stays the one the server runs.",
        "Die Welt wird vor jedem Modpack-Wechsel, Import und jeder Wiederherstellung gesichert, und wann immer"
        " du sie hier sicherst. Eine Wiederherstellung sichert die Welt, wie sie ist, zuerst, setzt dann die"
        " Sicherung ein und startet den Server; startet er nicht, kommt die Welt von vorher zurück. Das Modpack"
        " bleibt das, mit dem der Server läuft.",
        "Świat jest zabezpieczany przed każdą zmianą modpacka, importem i przywróceniem, a także zawsze, gdy"
        " zrobisz to tutaj. Przywrócenie najpierw zabezpiecza świat w obecnym stanie, potem wstawia kopię i"
        " uruchamia serwer; jeśli się nie uruchomi, wraca poprzedni świat. Modpack zostaje ten, na którym działa"
        " serwer.",
    ),
    "backup_now": ("Back the world up now", "Welt jetzt sichern", "Zabezpiecz świat teraz"),
    "backups_heading": ("Backups", "Sicherungen", "Kopie zapasowe"),
    "no_backups": ("No backup yet.", "Noch keine Sicherung.", "Jeszcze brak kopii zapasowych."),
    "backup_reason_pack": ("before a modpack switch", "vor einem Modpack-Wechsel", "przed zmianą modpacka"),
    "backup_reason_import": ("before an import", "vor einem Import", "przed importem"),
    "backup_reason_restore": ("before a restore", "vor einer Wiederherstellung", "przed przywróceniem"),
    "backup_reason_manual": ("backed up by hand", "von Hand gesichert", "zabezpieczona ręcznie"),
    "backup_reason_replaced": (
        "the world a restore by an administrator replaced",
        "die Welt, die eine Wiederherstellung durch einen Administrator ersetzte",
        "świat zastąpiony przy przywróceniu przez administratora",
    ),
    "backup_reason_other": ("other", "andere", "inna"),
    "backup_restore": ("Restore", "Wiederherstellen", "Przywróć"),
    "backup_restore_confirm": (
        "Replace the world with this backup",
        "Welt durch diese Sicherung ersetzen",
        "Zastąp świat tą kopią",
    ),
    # The messages after a control form.
    "m_start_asked": (
        "The server starts within a minute or two; this page shows when it is online.",
        "Der Server startet in ein, zwei Minuten; diese Seite zeigt, wann er online ist.",
        "Serwer uruchomi się w ciągu minuty lub dwóch; ta strona pokaże, kiedy będzie online.",
    ),
    "m_stop_asked": (
        "The server stops shortly, after telling the players.",
        "Der Server hält gleich an, nachdem er es den Spielern gesagt hat.",
        "Serwer wkrótce się zatrzyma, po powiadomieniu graczy.",
    ),
    "m_restart_asked": (
        "The server restarts shortly, after telling the players.",
        "Der Server startet gleich neu, nachdem er es den Spielern gesagt hat.",
        "Serwer wkrótce uruchomi się ponownie, po powiadomieniu graczy.",
    ),
    "m_settings_asked": (
        "Sent; the recent actions show when it is done.",
        "Gesendet; die letzten Aktionen zeigen, wann es erledigt ist.",
        "Wysłano; ostatnie działania pokażą, kiedy zostanie wykonane.",
    ),
    "m_player_asked": (
        "Sent; the recent actions show when it is done.",
        "Gesendet; die letzten Aktionen zeigen, wann es erledigt ist.",
        "Wysłano; ostatnie działania pokażą, kiedy zostanie wykonane.",
    ),
    "m_backup_asked": (
        "The world is backed up within a minute or two; the backup then shows below.",
        "Die Welt wird in ein, zwei Minuten gesichert; die Sicherung erscheint dann unten.",
        "Świat zostanie zabezpieczony w ciągu minuty lub dwóch; kopia pojawi się wtedy poniżej.",
    ),
    "m_restore_asked": (
        "The restore begins shortly; the server page shows how it went.",
        "Die Wiederherstellung beginnt gleich; die Server-Seite zeigt, wie sie lief.",
        "Przywracanie wkrótce się rozpocznie; strona serwera pokaże, jak poszło.",
    ),
    "m_server_running": (
        "The server runs already, or is being changed.",
        "Der Server läuft schon oder wird gerade geändert.",
        "Serwer już działa lub jest właśnie zmieniany.",
    ),
    "m_start_waiting": (
        "A start is under way already.",
        "Ein Start läuft schon.",
        "Uruchamianie już trwa.",
    ),
    "m_start_limit": (
        "You have started the server often enough this hour; try again later.",
        "Du hast den Server in dieser Stunde oft genug gestartet; versuch es später wieder.",
        "Twój limit uruchomień serwera na tę godzinę się wyczerpał; spróbuj później.",
    ),
    "m_control_waiting": (
        "Enough actions are waiting already; try again in a few minutes.",
        "Es warten schon genug Aktionen; versuch es in einigen Minuten wieder.",
        "Czeka już dość działań; spróbuj za kilka minut.",
    ),
    "m_settings_invalid": (
        "A setting had a value it cannot take.",
        "Eine Einstellung hatte einen Wert, den sie nicht annehmen kann.",
        "Jedno z ustawień miało niedozwoloną wartość.",
    ),
    "m_settings_none": ("Nothing to change.", "Nichts zu ändern.", "Nic do zmiany."),
    "m_player_action": ("No such action.", "Diese Aktion gibt es nicht.", "Nie ma takiego działania."),
    "m_player_name": (
        "That is no Minecraft name: 3 to 16 letters, digits or _.",
        "Das ist kein Minecraft-Name: 3 bis 16 Buchstaben, Ziffern oder _.",
        "To nie jest nazwa Minecraft: od 3 do 16 liter, cyfr lub _.",
    ),
    "m_server_unknown": ("There is no such server.", "Diesen Server gibt es nicht.", "Nie ma takiego serwera."),
    "m_backup_missing": (
        "There is no such backup.",
        "Diese Sicherung gibt es nicht.",
        "Nie ma takiej kopii zapasowej.",
    ),
    # Several servers (the host's servers-status): the servers page, the header, the roles.
    "nav_servers": ("Servers", "Server", "Serwery"),
    "servers_title": ("Minecraft servers", "Minecraft-Server", "Serwery Minecraft"),
    "servers_intro": (
        "Every server of the family, with its address for the Minecraft client. Open one to see who plays,"
        " start it, sign up for it or download its modpack.",
        "Alle Server der Familie, mit ihrer Adresse für den Minecraft-Client. Öffne einen, um zu sehen, wer"
        " spielt, ihn zu starten, dich für ihn anzumelden oder sein Modpack herunterzuladen.",
        "Wszystkie serwery rodziny, z adresem dla klienta Minecraft. Otwórz jeden, aby zobaczyć, kto gra,"
        " uruchomić go, zapisać się na niego lub pobrać jego modpack.",
    ),
    "no_servers": ("There is no server yet.", "Es gibt noch keinen Server.", "Nie ma jeszcze serwera."),
    "server_open": ("Open", "Öffnen", "Otwórz"),
    "server_owner": ("Owner: {owner}", "Besitzer: {owner}", "Właściciel: {owner}"),
    "server_no_owner": (
        "No owner: any maintainer",
        "Kein Besitzer: jeder Maintainer",
        "Brak właściciela: każdy opiekun",
    ),
    "server_managers": ("Managers: {managers}", "Verwalter: {managers}", "Zarządcy: {managers}"),
    "role_owner": ("you own it", "du besitzt ihn", "jesteś właścicielem"),
    "role_maintainer": ("you are a maintainer", "du bist Maintainer", "jesteś opiekunem"),
    "role_manager": ("you manage it", "du verwaltest ihn", "zarządzasz nim"),
    "role_player": ("you play", "du spielst", "grasz"),
    "switch_label": ("Server", "Server", "Serwer"),
    "switch_button": ("Go", "Los", "Przejdź"),
    "registry_state_creating": ("being made", "wird angelegt", "w trakcie tworzenia"),
    "registry_state_deleting": ("being deleted", "wird gelöscht", "w trakcie usuwania"),
    "registry_state_failed": ("failed", "gestört", "awaria"),
    "server_registry_creating": (
        "This server is being made; its pages work once it is ready.",
        "Dieser Server wird gerade angelegt; seine Seiten funktionieren, sobald er fertig ist.",
        "Ten serwer jest właśnie tworzony; jego strony zadziałają, gdy będzie gotowy.",
    ),
    "server_registry_deleting": (
        "This server is being deleted: nothing can be changed on it any more.",
        "Dieser Server wird gerade gelöscht: an ihm lässt sich nichts mehr ändern.",
        "Ten serwer jest właśnie usuwany: nie można już niczego w nim zmienić.",
    ),
    "server_registry_failed": (
        "Something went wrong with this server; a maintainer has been told. Nothing can be changed for now.",
        "Mit diesem Server ist etwas schiefgegangen; die Maintainer wissen Bescheid. Vorerst lässt sich nichts"
        " ändern.",
        "Coś poszło nie tak z tym serwerem; opiekunowie wiedzą o tym. Na razie nie można niczego zmienić.",
    ),
    "read_only_notice": (
        "The portal is read-only for now (maintenance, or the servers' state is not current): you can look"
        " and download, changes wait.",
        "Das Portal ist gerade schreibgeschützt (Wartung, oder der Zustand der Server ist nicht aktuell): du"
        " kannst schauen und herunterladen, Änderungen warten.",
        "Portal jest na razie tylko do odczytu (konserwacja lub stan serwerów nie jest aktualny): możesz"
        " przeglądać i pobierać, zmiany muszą poczekać.",
    ),
    "server_other_running": (
        "{title} runs now; one server runs at a time.",
        "{title} läuft gerade; es läuft immer nur ein Server.",
        "{title} właśnie działa; naraz działa tylko jeden serwer.",
    ),
    "server_start_whitelist": (
        "Only the players on this server's whitelist start it: sign up on its Join page first.",
        "Nur die Spieler auf der Whitelist dieses Servers starten ihn: melde dich zuerst auf seiner"
        " Beitreten-Seite an.",
        "Uruchomić go mogą tylko gracze z białej listy tego serwera: najpierw zapisz się na stronie Dołącz.",
    ),
    "update_pending": (
        "The portal waits for an update that matches the servers' new state; try again in a few minutes.",
        "Das Portal wartet auf ein Update, das zum neuen Zustand der Server passt; versuch es in ein paar"
        " Minuten wieder.",
        "Portal czeka na aktualizację zgodną z nowym stanem serwerów; spróbuj ponownie za kilka minut.",
    ),
    "managers_only": (
        "This page is for the server's managers and the maintainers only.",
        "Diese Seite ist nur für die Verwalter des Servers und die Maintainer.",
        "Ta strona jest tylko dla zarządców serwera i opiekunów.",
    ),
    "backup_reason_final": (
        "the last before a deletion",
        "die letzte vor einer Löschung",
        "ostatnia przed usunięciem",
    ),
    "m_read_only": (
        "The portal is read-only for now: nothing was changed.",
        "Das Portal ist gerade schreibgeschützt: nichts wurde geändert.",
        "Portal jest na razie tylko do odczytu: niczego nie zmieniono.",
    ),
    "m_stale_instance": (
        "This server was deleted and made again since the page was shown: nothing was changed. Look again.",
        "Dieser Server wurde seit dem Anzeigen der Seite gelöscht und neu angelegt: nichts wurde geändert."
        " Schau noch einmal.",
        "Ten serwer został usunięty i utworzony ponownie od wyświetlenia strony: niczego nie zmieniono."
        " Sprawdź jeszcze raz.",
    ),
    "m_server_unavailable": (
        "Nothing can be changed on this server now (it is being made or deleted).",
        "An diesem Server lässt sich gerade nichts ändern (er wird angelegt oder gelöscht).",
        "Na tym serwerze nie można teraz niczego zmienić (jest tworzony lub usuwany).",
    ),
    "m_start_whitelist": (
        "Only the players on this server's whitelist start it: sign up first.",
        "Nur die Spieler auf der Whitelist dieses Servers starten ihn: melde dich zuerst an.",
        "Uruchomić go mogą tylko gracze z białej listy tego serwera: najpierw się zapisz.",
    ),
    "m_backup_final": (
        "Only the maintainers restore the last backup before a deletion.",
        "Nur die Maintainer stellen die letzte Sicherung vor einer Löschung wieder her.",
        "Ostatnią kopię przed usunięciem przywracają tylko opiekunowie.",
    ),
    "ctl_other_running": (
        "Another server runs; one runs at a time.",
        "Ein anderer Server läuft; es läuft immer nur einer.",
        "Działa inny serwer; naraz działa tylko jeden.",
    ),
    "ctl_replace_refused": (
        "The other server could not be stopped for this one.",
        "Der andere Server ließ sich für diesen nicht anhalten.",
        "Nie udało się zatrzymać drugiego serwera dla tego.",
    ),
    "ctl_waiting_slot": (
        "Waiting until no other server runs.",
        "Wartet, bis kein anderer Server läuft.",
        "Czeka, aż żaden inny serwer nie będzie działał.",
    ),
    "ctl_not_routed": (
        "The server started but cannot be reached yet; tell a maintainer.",
        "Der Server ist gestartet, aber noch nicht erreichbar; sag einem Maintainer Bescheid.",
        "Serwer się uruchomił, ale nie jest jeszcze osiągalny; powiadom opiekuna.",
    ),
    "ctl_stale_instance": (
        "The request was for a server deleted since.",
        "Die Anfrage galt einem inzwischen gelöschten Server.",
        "Prośba dotyczyła serwera, który został już usunięty.",
    ),
    "ctl_not_allowed": (
        "The person who asked may not do this on this server.",
        "Wer gefragt hat, darf das auf diesem Server nicht.",
        "Osoba, która poprosiła, nie może tego zrobić na tym serwerze.",
    ),
}


def choose(accept_language: str) -> str:
    """The language for an Accept-Language header: the one of LANGUAGES the browser wants most
    (the first of equals), English when none."""
    best, best_q = "en", 0.0
    for item in accept_language.split(",")[:32]:
        tag, _, params = item.strip().partition(";")
        primary = tag.strip().split("-")[0].lower()
        quality = 1.0
        params = params.strip()
        if params.startswith("q="):
            try:
                quality = float(params[2:])
            except ValueError:
                quality = 0.0
        if primary in LANGUAGES and quality > best_q:
            best, best_q = primary, quality
    return best


def text(lang: str, key: str) -> str:
    """A text in a language (English when the language is unknown)."""
    return TEXTS[key][LANGUAGES.index(lang) if lang in LANGUAGES else 0]
