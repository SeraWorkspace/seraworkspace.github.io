from dataclasses import dataclass

SWEEP_VERSIONS = 15


@dataclass(frozen=True, slots=True)
class Client:
    key: str
    label: str
    note: str
    person: bool = False


CLIENTS: dict[str, Client] = {
    client.key: client
    for client in (
        Client(
            key="mirror",
            label="Mirror syncs",
            note="bandersnatch, Nexus, devpi and Artifactory copy every new file of every package.",
        ),
        Client(
            key="unknown",
            label="No program named",
            note="Requests that name no client at all: caches, CDNs and crawlers.",
        ),
        Client(
            key="browser",
            label="Browsers, crawlers",
            note="Requests from a browser: mostly crawlers and link checkers, a few manual downloads.",
        ),
        Client(
            key="script",
            label="Scripts",
            note="python-requests and other HTTP libraries: scanners, indexers and bots.",
        ),
        Client(
            key="ci",
            label="CI installs",
            note="pip or uv running in a CI service, as flagged in the request.",
        ),
        Client(
            key="sweep",
            label="Version sweeps",
            note=(
                f"pip or uv from one location, OS and Python that fetched {SWEEP_VERSIONS} "
                "or more releases: scanners and test rigs."
            ),
        ),
        Client(
            key="people",
            label="Installs by people",
            note="pip, uv, poetry or pdm outside CI and outside version sweeps.",
            person=True,
        ),
    )
}

INSTALLERS = frozenset({"pip", "uv", "poetry", "pdm", "pipenv", "conda"})

AGENTS: dict[str, str] = {
    "bandersnatch": "mirror",
    "Nexus": "mirror",
    "devpi": "mirror",
    "Artifactory": "mirror",
    "z3c.pypimirror": "mirror",
    "pep381client": "mirror",
    "": "unknown",
    "Browser": "browser",
    "requests": "script",
}


NUGET_WINDOW_DAYS = 42

NUGET_OLDEST = 6

NUGET_CLIENTS: dict[str, str] = {
    **dict.fromkeys(
        (
            "JetBrains ReSharper",
            "MonoDevelop",
            "NuGet",
            "NuGet .NET Core MSBuild Task",
            "NuGet Add Package Dialog",
            "NuGet Client V3",
            "NuGet Command Line",
            "NuGet Cross-Platform Command Line",
            "NuGet Desktop MSBuild Task",
            "NuGet MSBuild Task",
            "NuGet Package Manager Console",
            "NuGet Shim",
            "NuGet VS Packages Dialog - Solution",
            "NuGet VS PowerShell Console",
            "NuGet VS VSIX",
            "NuGet Visual Studio Extension",
            "Paket",
            "Visual Studio",
        ),
        "people",
    ),
    **dict.fromkeys(
        (
            "(unknown)",
            "Browsers",
            "Browsers (Mobile)",
            "Edge",
            "NuGet Package Explorer",
        ),
        "unnamed",
    ),
}


UNNAMED: frozenset[str] = frozenset(
    agent for agent, client in AGENTS.items() if client in {"mirror", "unknown"}
)


def classify(installer: str, *, ci: bool = False, sweep: bool = False) -> str:
    if installer not in INSTALLERS:
        return AGENTS.get(installer, "script")

    if ci:
        return "ci"

    return "sweep" if sweep else "people"


def nuget_client(name: str, version: str) -> str:
    client = NUGET_CLIENTS.get(name, "bots")

    if client != "people" or name == "Paket":
        return client

    major = version.split(".")[0]

    return "people" if major.isdigit() and int(major) >= NUGET_OLDEST else "unnamed"
