"""HTTP access to the sources, with retries."""

import requests
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

TIMEOUT_SECONDS = 150  # the first ECB request for a series can take over a minute


class SourceUnavailable(Exception):
    """A source did not deliver the data requested."""


class _Temporary(SourceUnavailable):
    """Worth retrying: timeout, connection error, HTTP 429 or 5xx."""


@retry(
    retry=retry_if_exception_type(_Temporary),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=5, max=60),
    reraise=True,
)
def get_with_retry(url: str, params: dict | None = None) -> requests.Response:
    """GET a URL. Raises SourceUnavailable after 3 attempts, or at once if a retry cannot help."""
    try:
        response = requests.get(url, params=params, timeout=TIMEOUT_SECONDS)
    except (requests.Timeout, requests.ConnectionError) as exc:
        raise _Temporary(f"{url}: {exc}") from exc
    if response.status_code == 429 or response.status_code >= 500:
        raise _Temporary(f"{url}: HTTP {response.status_code}")
    if not response.ok:
        raise SourceUnavailable(f"{url}: HTTP {response.status_code}")
    return response
