"""The pages' words in English, German and Polish, chosen by the browser's Accept-Language."""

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
