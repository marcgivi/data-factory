"""HTTP access to the sources, with retries."""

import requests
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

# The ECB often times out or answers 504 the first time a series is requested; it then has the
# answer ready, so being patient works.
ATTEMPTS = 6
TIMEOUT_SECONDS = 150  # the first ECB request for a series can take over a minute

NETWORK_ERRORS = (
    requests.Timeout,
    requests.ConnectionError,
    requests.exceptions.ChunkedEncodingError,  # the connection dropped halfway
    requests.exceptions.ContentDecodingError,
)


class SourceUnavailable(Exception):
    """A source did not deliver the data requested."""


class _Temporary(SourceUnavailable):
    """Worth retrying: network error, HTTP 429 or 5xx."""


@retry(
    retry=retry_if_exception_type(_Temporary),
    stop=stop_after_attempt(ATTEMPTS),
    wait=wait_exponential(multiplier=5, max=60),
    reraise=True,
)
def get_with_retry(url: str, params: dict | None = None) -> requests.Response:
    """GET a URL. Raises SourceUnavailable after 6 attempts, or at once if a retry cannot help."""
    try:
        response = requests.get(url, params=params, timeout=TIMEOUT_SECONDS)
    except NETWORK_ERRORS as exc:
        raise _Temporary(f"{url}: {exc}") from exc
    except requests.RequestException as exc:
        raise SourceUnavailable(f"{url}: {exc}") from exc
    if response.status_code == 429 or response.status_code >= 500:
        raise _Temporary(f"{url}: HTTP {response.status_code}")
    if not response.ok:
        raise SourceUnavailable(f"{url}: HTTP {response.status_code}")
    return response
