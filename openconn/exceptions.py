class ConnectorError(Exception):
    """Base for all connector errors."""


class ConnectorNotFoundError(ConnectorError):
    """Raised when looking up an unregistered connector key."""


class ActionError(ConnectorError):
    """Raised when an action fails (auth error, API error, bad params)."""


class ConnectorConnectionError(ConnectorError):
    """Raised when connect() fails."""
