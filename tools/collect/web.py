import json
import os
import time
import urllib.request
from dataclasses import dataclass
from typing import Any


class FetchError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class Web:
    timeout: int = 60
    attempts: int = 3
    pause: float = 2.0
    agent: str = "seraplot-downloads/1.0"

    def headers(self, url: str, *, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers = {
            "User-Agent": self.agent,
            "Accept": "application/json",
        }
        token = os.environ.get("GITHUB_TOKEN", "")

        if token and url.startswith("https://api.github.com/"):
            headers["Authorization"] = f"Bearer {token}"

        return headers | (extra or {})

    def read(
        self,
        url: str,
        *,
        body: bytes | None = None,
        headers: dict[str, str] | None = None,
    ) -> bytes:
        request = urllib.request.Request(
            url,
            data=body,
            headers=self.headers(url, extra=headers),
            method="POST" if body is not None else "GET",
        )
        failure: OSError | None = None

        for attempt in range(self.attempts):
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    return response.read()
            except OSError as error:
                failure = error
                time.sleep(self.pause * (attempt + 1))

        raise FetchError(f"could not read {url}: {failure}")

    def json(self, url: str, **options: Any) -> Any:
        return json.loads(self.read(url, **options).decode("utf-8"))

    def text(self, url: str, **options: Any) -> str:
        return self.read(url, **options).decode("utf-8")
