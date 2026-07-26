class OBDResponseError(Exception):
    """Base exception for invalid or unexpected OBD responses."""


class InvalidOBDResponseError(OBDResponseError):
    """Raised when an OBD response cannot be parsed or validated."""


class NoDataOBDResponseError(OBDResponseError):
    """Raised when the vehicle reports that no data is available."""
