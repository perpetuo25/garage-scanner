import argparse
from collections.abc import Callable, Sequence

from garage_scanner.elm327 import ELM327
from garage_scanner.obd import (
    DiagnosticTroubleCode,
    DEFAULT_FREEZE_FRAME_PIDS,
    NoDataOBDResponseError,
    OBDResponseError,
    ReadinessStatus,
    get_pid_definition,
    parse_permanent_dtc_response,
    parse_pending_dtc_response,
    parse_stored_dtc_response,
    parse_freeze_frame_dtc,
    parse_freeze_frame_reading,
    parse_live_data,
    parse_readiness_current_drive,
    parse_readiness_since_clear,
    parse_calibration_identifications,
    parse_calibration_verification_numbers,
    parse_vehicle_identification_number,
    validate_clear_dtc_response,
)
from garage_scanner.serial_manager import (
    SerialConnectionError,
    SerialDeviceNotFoundError,
    SerialManager,
)


DEFAULT_LIVE_DATA_PIDS = [
    0x04,
    0x05,
    0x0C,
    0x0D,
    0x0F,
    0x10,
    0x11,
]


def print_header() -> None:
    """Print the Garage Scanner command-line header."""

    print()
    print("Garage Scanner")
    print("=" * 50)
    print()


def print_reading(pid: int, response: str) -> None:
    """Decode and print a live OBD-II sensor reading."""

    try:
        reading = parse_live_data(response, pid=pid)
    except OBDResponseError as error:
        definition = get_pid_definition(pid)
        print(f"{definition.name:<30} Error: {error}")
        return

    print(
        f"{reading.name:<30} "
        f"{reading.value} {reading.unit}"
    )


def read_live_data(adapter: ELM327) -> None:
    """Read and print the default live-data PIDs."""

    print("Reading live data...")
    print("-" * 50)

    for pid in DEFAULT_LIVE_DATA_PIDS:
        definition = get_pid_definition(pid)

        try:
            response = adapter.query_pid(pid)
            print_reading(pid, response)
        except TimeoutError:
            print(f"{definition.name:<30} Timeout")
        except Exception as error:
            print(f"{definition.name:<30} Error: {error}")


def read_diagnostic_trouble_codes(adapter: ELM327) -> None:
    """Read and print stored, pending, and permanent trouble codes."""

    print()
    print("Reading diagnostic trouble codes...")
    print("-" * 50)

    _read_dtc_group(
        adapter=adapter,
        label="Stored DTCs",
        service=0x03,
        parser=parse_stored_dtc_response,
    )
    _read_dtc_group(
        adapter=adapter,
        label="Pending DTCs",
        service=0x07,
        parser=parse_pending_dtc_response,
    )
    _read_dtc_group(
        adapter=adapter,
        label="Permanent DTCs",
        service=0x0A,
        parser=parse_permanent_dtc_response,
    )


def read_freeze_frame(adapter: ELM327) -> None:
    """Read and print the DTC and selected PID values from freeze-frame data."""

    print()
    print("Reading freeze-frame data...")
    print("-" * 50)

    try:
        response = adapter.query_pid(0x02, service=0x02)
        trouble_code = parse_freeze_frame_dtc(response)
    except TimeoutError:
        print("Freeze-frame DTC: Timeout")
        return
    except Exception as error:
        print(f"Freeze-frame DTC: Error: {error}")
        return

    if trouble_code is None:
        print("No freeze-frame data found.")
        return

    print(f"Freeze-frame DTC: {trouble_code.code}")

    for pid in DEFAULT_FREEZE_FRAME_PIDS:
        definition = get_pid_definition(pid)

        try:
            response = adapter.query_pid(pid, service=0x02)
            reading = parse_freeze_frame_reading(response, pid)
        except TimeoutError:
            print(f"{definition.name:<30} Timeout")
        except Exception as error:
            print(f"{definition.name:<30} Error: {error}")
        else:
            print(f"{reading.name:<30} {reading.value} {reading.unit}")


def read_readiness_monitors(adapter: ELM327) -> None:
    """Read and print readiness status since clearing and for this drive cycle."""

    print()
    print("Reading readiness monitors...")
    print("-" * 50)
    _read_readiness_status(
        adapter=adapter,
        pid=0x01,
        label="Since DTCs were cleared",
        parser=parse_readiness_since_clear,
    )
    _read_readiness_status(
        adapter=adapter,
        pid=0x41,
        label="Current drive cycle",
        parser=parse_readiness_current_drive,
    )


def _read_readiness_status(
    adapter: ELM327,
    pid: int,
    label: str,
    parser: Callable[[str], ReadinessStatus],
) -> None:
    """Read and print one readiness status response."""

    print(f"{label}:")

    try:
        status = parser(adapter.query_pid(pid))
    except TimeoutError:
        print("  Timeout")
        return
    except Exception as error:
        print(f"  Error: {error}")
        return

    print(f"  MIL: {'ON' if status.mil_on else 'OFF'}")
    print(f"  Stored DTC count: {status.diagnostic_trouble_code_count}")
    print(f"  Ignition type: {status.ignition_type}")

    for monitor in status.monitors:
        if monitor.supported:
            state = "Ready" if monitor.complete else "Not ready"
            print(f"  {monitor.name}: {state}")


def read_vehicle_information(adapter: ELM327) -> None:
    """Read and print standard Mode 09 vehicle identification information."""

    print()
    print("Reading vehicle information...")
    print("-" * 50)
    _read_vehicle_information_item(
        adapter=adapter,
        label="VIN",
        pid=0x02,
        parser=parse_vehicle_identification_number,
    )
    _read_vehicle_information_item(
        adapter=adapter,
        label="Calibration ID",
        pid=0x04,
        parser=parse_calibration_identifications,
    )
    _read_vehicle_information_item(
        adapter=adapter,
        label="CVN",
        pid=0x06,
        parser=parse_calibration_verification_numbers,
    )


def _read_vehicle_information_item(
    adapter: ELM327,
    label: str,
    pid: int,
    parser: Callable[[str], str | tuple[str, ...]],
) -> None:
    """Read and print a Mode 09 information item."""

    try:
        value = parser(adapter.query_pid(pid, service=0x09))
    except TimeoutError:
        print(f"{label}: Timeout")
        return
    except NoDataOBDResponseError:
        print(f"{label}: Not supported by the vehicle or no data available.")
        return
    except Exception as error:
        print(f"{label}: Error: {error}")
        return

    if isinstance(value, str):
        print(f"{label}: {value}")
        return

    for item in value:
        print(f"{label}: {item}")


def _read_dtc_group(
    adapter: ELM327,
    label: str,
    service: int,
    parser: Callable[[str], list[DiagnosticTroubleCode]],
) -> None:
    """Read and print the codes returned by one OBD-II service."""

    print(f"{label}:")

    try:
        codes = parser(adapter.query_service(service))
    except TimeoutError:
        print("  Timeout")
        return
    except Exception as error:
        print(f"  Error: {error}")
        return

    if not codes:
        print("  No codes found.")
        return

    for trouble_code in codes:
        print(f"  {trouble_code.code}")


def clear_diagnostic_trouble_codes(adapter: ELM327) -> None:
    """Clear DTCs only after an explicit console confirmation."""

    print()
    print("Warning: this clears stored and pending DTCs, freeze-frame data,")
    print("and resets readiness monitors to not ready.")
    confirmation = input("Type CLEAR to continue: ")

    if confirmation != "CLEAR":
        print("DTC clearing cancelled.")
        return

    try:
        validate_clear_dtc_response(adapter.query_service(0x04))
    except TimeoutError:
        print("DTC clearing timed out.")
    except Exception as error:
        print(f"DTC clearing failed: {error}")
    else:
        print("DTCs cleared. Readiness monitors are now not ready.")


def parse_arguments(arguments: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse command-line options for the development CLI."""

    parser = argparse.ArgumentParser(description="Garage Scanner development CLI")
    parser.add_argument(
        "--clear-dtcs",
        action="store_true",
        help="Clear stored and pending DTCs after a typed confirmation.",
    )

    return parser.parse_args(arguments)


def run(arguments: Sequence[str] | None = None) -> None:
    """Run the Garage Scanner command-line application."""

    parsed_arguments = parse_arguments(arguments)
    print_header()

    serial_manager = SerialManager()

    try:
        device = serial_manager.find_supported_device()

        print(f"Adapter found: {device.port}")
        print(f"Description: {device.description}")
        print(f"Hardware ID: {device.hardware_id}")

        serial_manager.connect(device)
        print("Serial connection opened.")
        print()

        adapter = ELM327(serial_manager)

        print("Initializing adapter...")
        adapter.initialize()
        print("Adapter initialized.")
        print()

        read_live_data(adapter)
        read_diagnostic_trouble_codes(adapter)
        read_freeze_frame(adapter)
        read_readiness_monitors(adapter)
        read_vehicle_information(adapter)

        if parsed_arguments.clear_dtcs:
            clear_diagnostic_trouble_codes(adapter)

    except SerialDeviceNotFoundError as error:
        print(f"Adapter error: {error}")
    except SerialConnectionError as error:
        print(f"Connection error: {error}")
    except KeyboardInterrupt:
        print()
        print("Scanner interrupted by user.")
    except Exception as error:
        print()
        print(f"Scanner error: {error}")
    finally:
        if serial_manager.is_connected:
            serial_manager.disconnect()
            print()
            print("Serial connection closed.")
