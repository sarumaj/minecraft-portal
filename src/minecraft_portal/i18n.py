"""The pages' words in English, German and Polish, chosen by the browser's Accept-Language."""

from __future__ import annotations

LANGUAGES = ("en", "de", "pl")

# Each text in the three languages; {name}-style fields are filled in escaped (ui.t).
TEXTS: dict[str, tuple[str, str, str]] = {
    # The header and the pages' titles.
    "nav_pack": ("Modpack", "Modpack", "Modpack"),
    "nav_join": ("Join", "Beitreten", "Dołącz"),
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
