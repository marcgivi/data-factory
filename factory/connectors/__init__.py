"""One connector per source. To add a source, write its connector and register it here."""

from factory.connectors.base import Connector
from factory.connectors.ecb import EcbConnector

_CONNECTORS: dict[str, Connector] = {c.source: c for c in (EcbConnector(),)}


def get_connector(source: str) -> Connector:
    return _CONNECTORS[source]
