import time

import serial
from garage_scanner.obd.response import normalize_response
from garage_scanner.serial_manager import SerialManager


class ELM327CommunicationError(Exception):
    """Raised when the ELM327 adapter does not return a valid response."""


class ELM327:
    """Provide basic communication with an ELM327-compatible adapter."""

    COMMAND_TERMINATOR = "\r"
    RESPONSE_PROMPT = ">"

    def __init__(self, serial_manager: SerialManager) -> None:
        self.serial_manager = serial_manager

    def send_command(
        self,
        command: str,
        timeout: float = 3.0,
    ) -> str:
        """Send a command and return the normalized adapter response."""

        connection = self.serial_manager.connection

        if connection is None or not connection.is_open:
            raise ELM327CommunicationError(
                "The serial connection is not open."
            )

        connection.reset_input_buffer()
        connection.reset_output_buffer()

        payload = f"{command.strip()}{self.COMMAND_TERMINATOR}"
        connection.write(payload.encode("ascii"))
        connection.flush()

        response = self._read_response(connection, timeout)

        if not response:
            raise ELM327CommunicationError(
                f"No response received for command: {command}"
            )

        return response

    def reset(self) -> str:
        """Reset the ELM327 adapter."""

        return self.send_command("ATZ", timeout=5.0)

    def identify(self) -> str:
        """Return the adapter identification string."""

        return self.send_command("ATI")

    def describe_active_protocol(self) -> str:
        """Return the adapter's description of the active vehicle protocol."""

        return self.send_command("ATDP")

    def get_active_protocol_number(self) -> str:
        """Return the adapter's active protocol number or automatic selection."""

        return self.send_command("ATDPN")

    def _read_response(
        self,
        connection: serial.Serial,
        timeout: float,
    ) -> str:
        """Read serial data until the ELM327 prompt or timeout is reached."""

        deadline = time.monotonic() + timeout
        response = bytearray()

        while time.monotonic() < deadline:
            if connection.in_waiting:
                chunk = connection.read(connection.in_waiting)
                response.extend(chunk)

                if self.RESPONSE_PROMPT.encode("ascii") in response:
                    break

            time.sleep(0.05)

        return normalize_response(response.decode(errors="ignore"))

    def disable_echo(self) -> str:
        """Disable command echo in adapter responses."""

        return self.send_command("ATE0")

    def disable_line_feeds(self) -> str:
        """Disable line feed characters in adapter responses."""

        return self.send_command("ATL0")

    def disable_spaces(self) -> str:
        """Disable spaces in hexadecimal adapter responses."""

        return self.send_command("ATS0")

    def disable_headers(self) -> str:
        """Disable protocol headers in OBD responses."""

        return self.send_command("ATH0")

    def enable_automatic_protocol(self) -> str:
        """Configure the adapter to detect the vehicle protocol automatically."""

        return self.send_command("ATSP0")

    def query_supported_pids(self) -> str:
        """Request the list of supported OBD-II PIDs from the vehicle ECU."""

        return self.query_pid(0x00)

    def query_service(self, service: int) -> str:
        """Request an OBD-II service that does not include a PID."""

        self._validate_service(service)

        return self.send_command(f"{service:02X}", timeout=5.0)

    def query_pid(self, pid: int, service: int = 0x01) -> str:
        """Request a parameter identifier from the vehicle ECU."""

        self._validate_service(service)

        if not 0 <= pid <= 0xFF:
            raise ValueError("The OBD-II PID must be between 0x00 and 0xFF.")

        command = f"{service:02X}{pid:02X}"

        return self.send_command(command, timeout=5.0)

    @staticmethod
    def _validate_service(service: int) -> None:
        """Validate that an OBD-II service fits in one byte."""

        if not 0 <= service <= 0xFF:
            raise ValueError(
                "The OBD-II service must be between 0x00 and 0xFF.")

    def initialize(self) -> dict[str, str]:
        """Apply the standard adapter configuration."""

        return {
            "reset": self.reset(),
            "echo": self.disable_echo(),
            "line_feeds": self.disable_line_feeds(),
            "spaces": self.disable_spaces(),
            "headers": self.disable_headers(),
            "protocol": self.enable_automatic_protocol(),
        }
