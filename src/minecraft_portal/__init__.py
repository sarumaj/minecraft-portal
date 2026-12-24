"""The web portal of a family's Minecraft servers: the servers page and, for each server the host
reports (servers-status), its server page, modpack page, sign-up page, world import page and
backups page.

One program, run in one of five modes (MODE), each a container of its own behind a reverse
proxy with forward authentication (Remote-User, Remote-Groups, Remote-Email, Remote-Name):

    view     the pages, the downloads and the family's requests (writes <id>/requests.json only)
    decide   the decisions on requests by a server's managers and the maintainers (writes
             <id>/decisions.json only)
    packs    the maintainers' uploads and deletions of modpacks (writes the packs folder only)
    imports  the maintainers' world uploads and cancellations (writes the imports folder only)
    control  the starts, and the stops, restarts, players, settings, backups and restores by a
             server's managers and the maintainers (writes the control folder only)

See README.md for the routes, the mounts and the file contracts. Only the standard library.
"""

# The release bot writes it with each release (.cz.toml), as project.version in pyproject.toml.
__version__ = "0.5.0"
