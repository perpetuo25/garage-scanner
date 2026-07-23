class OBDResponseError(Exception):
    """Base exception for invalid or unexpected OBD responses."""


class InvalidOBDResponseError(OBDResponseError):
    """Raised when an OBD response cannot be parsed or validated."""
