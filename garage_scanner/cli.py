from garage_scanner.elm327 import ELM327
from garage_scanner.obd import (
    OBDResponseError,
    get_pid_definition,
    parse_live_data,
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


def run() -> None:
    """Run the Garage Scanner command-line application."""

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
