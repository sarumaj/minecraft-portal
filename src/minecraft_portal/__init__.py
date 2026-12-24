"""The web portal of a family's Minecraft server: the modpack page and the sign-up page.

One program, run in one of three modes (MODE), each a container of its own behind a reverse
proxy with forward authentication (Remote-User, Remote-Groups, Remote-Email):

    view    the pages, the downloads and the family's requests (writes requests.json only)
    decide  the maintainers' decisions on requests (writes decisions.json only)
    packs   the maintainers' uploads and deletions of modpacks (writes the packs folder only)

See README.md for the routes, the mounts and the file contracts. Only the standard library.
"""

# The release bot writes it with each release (.cz.toml), as project.version in pyproject.toml.
__version__ = "0.0.0"
