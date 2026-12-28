from garage_scanner.obd.dtc import DiagnosticTroubleCode, decode_dtc_bytes
from garage_scanner.obd.exceptions import OBDResponseError
from garage_scanner.obd.live_data import _parse_sensor_reading
from garage_scanner.obd.models import SensorReading
from garage_scanner.obd.response import extract_response_data, normalize_response


FREEZE_FRAME_SERVICE = 0x02
FREEZE_FRAME_DTC_PID = 0x02
DEFAULT_FREEZE_FRAME_PIDS = (
    0x04,
    0x05,
    0x0C,
    0x0D,
    0x0F,
    0x10,
    0x11,
)


def parse_freeze_frame_dtc(response: str) -> DiagnosticTroubleCode | None:
    """Parse the DTC that caused the current freeze-frame capture."""

    if normalize_response(response) in {"NO DATA", "NODATA"}:
        return None

    data = extract_response_data(
        response=response,
        service=FREEZE_FRAME_SERVICE,
        pid=FREEZE_FRAME_DTC_PID,
    )

    if len(data) < 2:
        raise OBDResponseError(
            "Freeze-frame PID 02 requires two DTC data bytes."
        )

    first_byte, second_byte = data[:2]

    if first_byte == 0x00 and second_byte == 0x00:
        return None

    return DiagnosticTroubleCode(
        code=decode_dtc_bytes(first_byte, second_byte),
    )


def parse_freeze_frame_reading(response: str, pid: int) -> SensorReading:
    """Parse a standard PID reading captured in the current freeze frame."""

    return _parse_sensor_reading(
        response=response,
        pid=pid,
        service=FREEZE_FRAME_SERVICE,
    )
