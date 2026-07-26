import re

from garage_scanner.obd.exceptions import NoDataOBDResponseError, OBDResponseError


ELM327_STATUS_MESSAGES = {
    "SEARCHING...",
    "SEARCHING",
    "NO DATA",
    "UNABLE TO CONNECT",
    "STOPPED",
    "BUS INIT: ERROR",
    "CAN ERROR",
    "?",
}


def normalize_obd_response(response: str) -> str:
    """Normalize an ELM327 response into uppercase hexadecimal data."""

    if not isinstance(response, str):
        raise TypeError("The OBD-II response must be a string.")

    lines = [
        line.strip().upper()
        for line in response.replace("\r", "\n").split("\n")
        if line.strip()
    ]

    if "NO DATA" in lines or "NODATA" in lines:
        raise NoDataOBDResponseError("The vehicle reported no data for this request.")

    hexadecimal_lines: list[str] = []

    for line in lines:
        if line in ELM327_STATUS_MESSAGES:
            continue

        normalized_line = re.sub(r"[^0-9A-F]", "", line)

        if normalized_line:
            hexadecimal_lines.append(normalized_line)

    normalized_response = "".join(hexadecimal_lines)

    if not normalized_response:
        status_messages = [line for line in lines if line in ELM327_STATUS_MESSAGES]

        if status_messages:
            raise OBDResponseError(
                f"The adapter reported status: {status_messages[-1]}."
            )

        raise OBDResponseError(
            "The response does not contain OBD-II hexadecimal data."
        )

    if len(normalized_response) % 2 != 0:
        raise OBDResponseError(
            "The OBD-II response contains an incomplete hexadecimal byte."
        )

    return normalized_response


def extract_response_data(
    response: str,
    service: int,
    pid: int | None = None,
) -> bytes:
    """Extract response bytes for an OBD-II service and optional PID."""

    normalized_response = normalize_obd_response(response)

    response_service = service + 0x40
    prefix = f"{response_service:02X}"

    if pid is not None:
        prefix += f"{pid:02X}"

    prefix_index = normalized_response.find(prefix)

    if prefix_index == -1:
        raise OBDResponseError(
            f"The response does not contain the expected prefix {prefix}."
        )

    data_start = prefix_index + len(prefix)
    data_hex = normalized_response[data_start:]

    if not data_hex:
        raise OBDResponseError(
            f"The response does not contain data after prefix {prefix}."
        )

    try:
        return bytes.fromhex(data_hex)
    except ValueError as error:
        raise OBDResponseError(
            "The response contains invalid hexadecimal data."
        ) from error


def normalize_response(response: str) -> str:
    """Remove prompts, empty lines, and surrounding whitespace."""

    lines = [
        line.strip()
        for line in response.replace(">", "").splitlines()
        if line.strip()
    ]

    return "\n".join(lines)
