import json
import os
import urllib.request
from dataclasses import dataclass
from typing import Any


class SourceError(RuntimeError):
    def __init__(self, message: str, *, detail: str = "") -> None:
        super().__init__(message)
        self.detail = detail


@dataclass(frozen=True, slots=True)
class Web:
    timeout: int = 30
    agent: str = "seraworkspace-site-builder"

    def headers(self, url: str) -> dict[str, str]:
        headers = {"User-Agent": self.agent}
        token = os.environ.get("GITHUB_TOKEN", "")

        if token and url.startswith("https://api.github.com/"):
            headers["Authorization"] = f"Bearer {token}"

        return headers

    def read(self, url: str) -> bytes:
        request = urllib.request.Request(url, headers=self.headers(url))

        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return response.read()
        except OSError as failure:
            raise SourceError(f"could not read {url}: {failure}") from failure

    def text(self, url: str) -> str:
        return self.read(url).decode("utf-8")

    def json(self, url: str) -> Any:
        return json.loads(self.text(url))

    def first(self, *urls: str) -> tuple[str, str]:
        failures: list[str] = []

        for url in urls:
            try:
                return url, self.text(url)
            except SourceError as failure:
                failures.append(str(failure))

        raise SourceError("; ".join(failures))
