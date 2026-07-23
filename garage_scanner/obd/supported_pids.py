from garage_scanner.obd.exceptions import OBDResponseError
from garage_scanner.obd.response import extract_response_data


def parse_supported_pids(response: str, base_pid: int = 0x00) -> list[int]:
    """Parse a supported PID bitmap returned by Mode 01."""

    data = extract_response_data(
        response=response,
        service=0x01,
        pid=base_pid,
    )

    if len(data) < 4:
        raise OBDResponseError(
            "The supported PID response must contain four bitmap bytes."
        )

    bitmap = int.from_bytes(data[:4], byteorder="big")
    supported_pids: list[int] = []

    for bit_index in range(32):
        mask = 1 << (31 - bit_index)

        if bitmap & mask:
            supported_pids.append(base_pid + bit_index + 1)

    return supported_pids
