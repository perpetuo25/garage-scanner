# Garage Scanner — Agent Instructions

## Project overview

Garage Scanner is a professional, modular, offline-first automotive diagnostic application built around ELM327-compatible OBD-II adapters.

The current console interface is only a development and validation tool. The final product will use a local graphical web interface.

The intended final architecture is:

```text
Local HTML/CSS/JavaScript interface
                ↓
             FastAPI
                ↓
     Garage Scanner services
                ↓
          OBD-II engine
                ↓
       ELM327 serial adapter
                ↓
             Vehicle
```

The project must be designed as a reusable diagnostic platform rather than a collection of vehicle-specific scripts.

---

## Main objectives

Garage Scanner should eventually support:

* Detection and connection of compatible serial adapters.
* ELM327 initialization and communication.
* Standard OBD-II live data.
* Continuous real-time monitoring.
* Diagnostic Trouble Codes.
* Freeze-frame data.
* Readiness monitors.
* Vehicle information.
* Session recording.
* Historical measurements.
* CSV export.
* Real-time charts.
* Local FastAPI backend.
* Local browser-based user interface.
* WebSocket-based live updates.
* Optional remote Rails integration.
* Manufacturer-specific diagnostics in later phases.
* Ford enhanced diagnostics after the standard OBD-II implementation is stable.

The system must remain modular enough to support other adapters and vehicle manufacturers in the future.

---

## Current technology stack

* Python 3.12
* pySerial
* pytest
* setuptools
* FastAPI planned
* WebSockets planned
* SQLite planned
* HTML, CSS, and JavaScript planned
* Optional Rails backend planned
* Conda environment: `garage-env`

---

## Current project structure

```text
garage-scanner/
├── AGENTS.md
├── README.md
├── LICENSE
├── main.py
├── pyproject.toml
├── garage_scanner/
│   ├── __init__.py
│   ├── cli.py
│   ├── elm327.py
│   ├── serial_manager.py
│   └── obd/
│       ├── __init__.py
│       ├── exceptions.py
│       ├── response.py
│       ├── supported_pids.py
│       ├── models.py
│       ├── pids.py
│       ├── live_data.py
│       └── dtc.py
└── tests/
    ├── test_serial_manager.py
    ├── test_elm327.py
    ├── test_obd.py
    ├── test_obd_live_data.py
    ├── test_obd_pids.py
    ├── test_obd_response.py
    └── test_obd_dtc.py
```

Do not assume every optional file already exists. Inspect the repository before making changes.

---

## Development methodology

Use the following order for every feature:

1. Analyze and design the feature.
2. Define models and interfaces.
3. Write or update unit tests.
4. Implement the feature.
5. Run the relevant test files.
6. Run the complete test suite.
7. Integrate with the hardware-facing layer.
8. Validate manually against a real adapter or vehicle when appropriate.
9. Continue to the next layer only when the current layer is stable.

Do not skip directly to the UI or hardware integration before the core logic has tests.

---

## General engineering rules

* Prefer reusable abstractions over vehicle-specific methods.
* Avoid duplicating parsing, normalization, validation, or transport logic.
* Keep serial communication separate from OBD-II interpretation.
* Keep OBD-II parsing separate from presentation.
* Keep the CLI thin.
* The CLI is not the final application interface.
* Do not place business logic directly in `main.py`.
* Do not place parsing logic directly in the UI.
* Do not make FastAPI endpoints communicate with pySerial directly.
* Use service objects or session managers between the API and hardware layers.
* Prefer dependency injection where it improves testability.
* Use explicit exceptions instead of returning ambiguous values.
* Preserve backward compatibility unless a refactor is intentionally approved.
* Do not introduce unnecessary external dependencies.
* Do not add manufacturer-specific behavior to standard OBD-II modules.
* Do not hardcode values that should belong in constants, registries, or configuration.
* Avoid global mutable state.
* Close serial connections safely.
* Ensure cleanup happens when errors or user interruptions occur.

---

## Language and style rules

* All source code must be written in English.
* All comments must be written in English.
* All docstrings must be written in English.
* All class, method, function, variable, module, and test names must be written in English.
* User-facing interface text may later support multiple languages.
* Prefer clear and explicit names over abbreviations.
* Use type hints in all public functions and methods.
* Use `from __future__ import annotations` when appropriate.
* Prefer immutable dataclasses using `@dataclass(frozen=True)` for parsed values and domain results.
* Follow PEP 8.
* Keep methods focused and reasonably small.
* Avoid comments that only repeat the code.
* Comments should explain intent, protocol behavior, or non-obvious decisions.

---

## Testing rules

* Use pytest.
* Every parser must have unit tests.
* Every supported PID formula must have tests.
* Every protocol error condition must have tests.
* Hardware access must be mocked in unit tests.
* Tests must not require a vehicle or USB adapter.
* Integration tests involving real hardware must be clearly separated from unit tests.
* When fixing a bug, add a regression test whenever possible.
* Do not delete a failing test merely to make the suite pass unless the tested behavior has intentionally been removed.
* Run the most relevant test file first.
* Run the complete test suite after the focused tests pass.

Standard commands:

```bash
python -m pip install -e ".[dev]"
pytest
```

Run an individual test file with:

```bash
pytest tests/test_obd_dtc.py
```

---

## Package and execution rules

The package is installed in editable mode:

```bash
python -m pip install -e ".[dev]"
```

The project entry point is intended to be:

```bash
garage-scanner
```

`main.py` must remain minimal:

```python
from garage_scanner.cli import run


if __name__ == "__main__":
    run()
```

Do not add application logic to `main.py`.

---

## Architecture boundaries

### `serial_manager.py`

Responsibilities:

* Enumerate serial devices.
* Identify supported USB serial chipsets.
* Open the selected serial port.
* Close the serial port.
* Report connection state.
* Translate pySerial and operating-system connection errors into project-specific exceptions.

It must not:

* Send OBD-II commands.
* Parse ELM327 responses.
* Decode PIDs.
* Decode DTCs.
* Contain UI logic.

Supported adapter chipsets currently include:

* CH340
* FTDI
* CP2102
* Prolific

Known CH340 hardware identifier:

```text
1A86:7523
```

Transient macOS serial errors such as `OSError: [Errno 22] Invalid argument` may occur. Connection retry behavior should remain bounded and explicit.

---

### `elm327.py`

Responsibilities:

* Send commands through an open serial connection.
* Read until the ELM327 prompt or timeout.
* Initialize the adapter.
* Configure echo, spaces, line feeds, headers, and protocol.
* Provide generic command/query methods.

It must not:

* Decode individual sensor formulas.
* Contain methods dedicated to a single sensor.
* Decode DTC bytes.
* Contain user-interface formatting.

Use generic methods such as:

```python
adapter.query_pid(0x0F)
```

Do not reintroduce methods such as:

```python
query_intake_air_temperature()
```

Response normalization must be shared through:

```python
garage_scanner.obd.response.normalize_response
```

Do not duplicate response normalization inside `ELM327`.

Current initialization includes:

```text
ATZ
ATE0
ATL0
ATS0
ATH0
ATSP0
```

Because `ATS0` disables spaces, vehicle responses may arrive in compact hexadecimal form:

```text
410C1EF8
```

Parsers must support compact responses.

---

### `obd/response.py`

Responsibilities:

* Normalize raw ELM327 text responses.
* Remove prompt characters.
* Remove empty lines.
* Preserve meaningful response content.
* Provide shared response utilities.

Both the ELM327 transport layer and OBD parsers may use this module.

Do not create multiple implementations of response normalization.

---

### `obd/pids.py`

Responsibilities:

* Define standard OBD-II PID metadata.
* Define PID names.
* Define units.
* Define decoder functions.
* Provide a PID registry.

Do not implement a large conditional chain when a registry-based design is appropriate.

Current supported live-data PIDs:

| PID    | Name                       |
| ------ | -------------------------- |
| `0x04` | Calculated engine load     |
| `0x05` | Engine coolant temperature |
| `0x0C` | Engine speed               |
| `0x0D` | Vehicle speed              |
| `0x0F` | Intake air temperature     |
| `0x10` | Mass air flow rate         |
| `0x11` | Absolute throttle position |

New standard PIDs should be added through the registry and covered by tests.

---

### `obd/live_data.py`

Responsibilities:

* Parse standard Mode 01 live-data responses.
* Resolve PID definitions through the registry.
* Return domain models such as `SensorReading`.

Preferred public API:

```python
parse_live_data(response, pid)
```

It must not:

* Read directly from serial ports.
* Format terminal output.
* Know about FastAPI or HTML.
* Contain vehicle-specific logic.

---

### `obd/dtc.py`

Responsibilities:

* Parse OBD-II Diagnostic Trouble Code responses.
* Decode two-byte DTC values.
* Return typed domain objects.
* Support standard DTC categories:

  * `P`: Powertrain
  * `C`: Chassis
  * `B`: Body
  * `U`: Network

Current model:

```python
@dataclass(frozen=True)
class DiagnosticTroubleCode:
    code: str
    description: str | None = None
```

Current parser:

```python
parse_dtc_response(response, expected_mode=0x03)
```

The parser must support hexadecimal data with or without spaces.

Examples:

```text
01 13 → P0113
01 71 → P0171
41 23 → C0123
81 05 → B0105
C1 00 → U0100
```

Zero-filled pairs such as `00 00` must be ignored.

Do not mix DTC description lookup with binary decoding unless the responsibilities remain clearly separated.

---

### `cli.py`

Responsibilities:

* Provide a temporary development interface.
* Connect the adapter.
* Initialize the ELM327.
* Execute diagnostic operations.
* Display results for manual validation.
* Catch and present expected application errors.
* Disconnect safely.

The CLI is a testing and development surface only.

Do not design new features around terminal-specific behavior. Core functionality must remain reusable by FastAPI and the graphical interface.

---

## Current completed work

### Serial communication

Implemented:

* Serial device enumeration.
* Supported-device detection.
* Serial connection.
* Serial disconnection.
* Connection state.
* Project-specific serial exceptions.
* Limited retry handling for transient connection errors.

### ELM327 communication

Implemented:

* Command sending.
* Response reading.
* Adapter reset.
* Adapter identification.
* Echo disable.
* Line-feed disable.
* Space disable.
* Header disable.
* Automatic protocol selection.
* Generic PID queries.
* Adapter initialization.

### Standard live data

Implemented:

* Generic live-data parser.
* PID registry.
* Sensor reading model.
* Support for PIDs `04`, `05`, `0C`, `0D`, `0F`, `10`, and `11`.
* CLI validation against a real vehicle.

Real vehicle values successfully obtained:

```text
Calculated engine load         34.509803921568626 %
Engine coolant temperature     79 °C
Engine speed                   766.0 rpm
Vehicle speed                  0 km/h
Intake air temperature         -40 °C
Mass air flow rate             3.6 g/s
Absolute throttle position     19.607843137254903 %
```

The `-40 °C` intake-air reading is a real diagnostic condition associated with the current test vehicle and is useful for validating DTC functionality.

### DTC parsing

Implemented or currently in progress:

* `DiagnosticTroubleCode` model.
* Standard DTC byte decoding.
* Stored-code response parser.
* Unit tests for powertrain, chassis, body, and network codes.
* Shared response normalization.
* Compact hexadecimal response support.

---

## Current development phase

The current phase is:

```text
Standard OBD-II Diagnostic Trouble Codes
```

Development order:

1. Mode 03 — Stored DTCs
2. Mode 07 — Pending DTCs
3. Mode 0A — Permanent DTCs
4. Mode 04 — Clear DTCs

Mode 04 must never be exposed as an accidental or automatic operation.

Clearing codes must require an explicit user action and later a confirmation step in the graphical interface.

Do not clear codes during tests against a real vehicle unless explicitly requested.

---

## Planned OBD-II roadmap

Follow this order unless there is a strong technical reason to change it:

1. Serial connection
2. ELM327 communication
3. Supported PID discovery
4. Standard live data
5. Stored DTCs
6. Pending DTCs
7. Permanent DTCs
8. Clear DTCs
9. Freeze-frame data
10. Readiness monitors
11. Vehicle information using Mode 09
12. Continuous monitoring sessions
13. FastAPI application layer
14. WebSocket live-data streaming
15. Local graphical interface
16. Session persistence
17. CSV export
18. Charts and statistics
19. Manufacturer-specific diagnostics
20. Ford enhanced diagnostics

Do not start Ford enhanced diagnostics until the standard OBD-II implementation is stable.

---

## Continuous live monitoring design

The final application must support continuous sensor monitoring from the graphical interface.

The intended flow is:

```text
User selects sensors
        ↓
User starts monitoring
        ↓
Monitoring service queries selected PIDs
        ↓
Readings are timestamped
        ↓
FastAPI sends updates through WebSocket
        ↓
Browser updates values and charts
        ↓
User stops the monitoring session
```

The monitoring system should eventually support:

* Start and stop controls.
* Configurable polling intervals.
* Selected PID lists.
* Current values.
* Previous values.
* Value differences.
* Minimum values.
* Maximum values.
* Average values.
* Timestamps.
* Session duration.
* Optional session persistence.
* CSV export.
* Real-time charts.
* Graceful adapter disconnection.
* Graceful browser disconnection.
* Bounded polling frequency.

Do not implement continuous monitoring as an infinite loop inside a FastAPI endpoint.

Create a dedicated service or session object.

Possible future structure:

```text
garage_scanner/
├── monitoring/
│   ├── __init__.py
│   ├── models.py
│   ├── session.py
│   └── live_monitor.py
├── api/
│   ├── __init__.py
│   ├── app.py
│   ├── dependencies.py
│   ├── routes/
│   └── websocket.py
└── web/
    ├── static/
    └── templates/
```

This structure is a direction, not a requirement. Inspect the existing code before creating directories.

---

## FastAPI rules for future work

When FastAPI is introduced:

* API routes must not directly manipulate the serial port.
* Use application services.
* Use dependency injection for access to scanner services.
* Return typed response models.
* Keep WebSocket communication separate from parsing.
* Handle one active adapter connection safely.
* Define behavior for multiple browser clients.
* Define ownership of active diagnostic sessions.
* Prevent overlapping commands from corrupting serial communication.
* Serialize access to the ELM327 adapter.
* Handle browser disconnects without leaving background polling active.
* Provide clear connection states:

  * disconnected
  * connecting
  * connected
  * initializing
  * ready
  * monitoring
  * error

The interface must be responsive for desktop, tablet, and mobile layouts.

---

## Safety rules

Automotive diagnostic operations can affect a running vehicle.

* Read-only operations are preferred by default.
* Never clear DTCs automatically.
* Never send undocumented commands without explicit intent.
* Never send actuator-control commands as part of standard diagnostics.
* Never assume the vehicle is stationary.
* Later UI operations that modify ECU state must display warnings.
* Do not hide communication or parsing failures.
* Preserve raw responses when useful for troubleshooting.
* Treat malformed responses as errors rather than silently producing incorrect values.
* Ensure serial connections close when the program exits.

---

## Error-handling rules

Use domain-specific exceptions where appropriate.

Examples:

* `SerialDeviceNotFoundError`
* `SerialConnectionError`
* `ELM327CommunicationError`
* `OBDResponseError`
* `InvalidOBDResponseError`
* `UnsupportedPIDError`

Error messages should provide useful context without exposing unnecessary internal details to end users.

Parsers should distinguish among:

* Empty response.
* `NO DATA`.
* Unsupported PID.
* Unexpected response mode.
* Invalid hexadecimal data.
* Incomplete bytes.
* Adapter status messages.
* Timeout.
* Serial connection failure.

---

## Refactoring rules

Before moving or renaming a function:

1. Search all imports and usages.
2. Update tests.
3. Update package exports in `__init__.py`.
4. Run focused tests.
5. Run the entire suite.

When shared logic is discovered:

* Move it to the lowest neutral layer that owns the responsibility.
* Update all consumers to import it.
* Remove the duplicate implementation.
* Add tests for the shared function.

Example already applied:

```text
ELM327._normalize_response
```

was moved to:

```text
garage_scanner.obd.response.normalize_response
```

This prevents the DTC parser and ELM327 transport layer from maintaining separate normalization logic.

---

## Agent workflow

Before changing code:

1. Read this file.
2. Inspect the current repository.
3. Read the relevant source files.
4. Read their tests.
5. Explain the intended change briefly.
6. Make the smallest coherent change.
7. Add or update tests.
8. Run focused tests.
9. Run the full test suite.
10. Report:

* Files changed.
* Design decisions.
* Tests executed.
* Remaining work.
* Any uncertainty or hardware validation still required.

Do not invent files, methods, classes, or behavior without checking the repository.

Do not assume code from a previous conversation still matches the repository.

The repository is the source of truth.

---

## Definition of done

A feature is complete when:

* Its responsibility is clearly placed in the architecture.
* Public APIs have type hints.
* Important behavior has unit tests.
* Error cases have tests.
* Focused tests pass.
* The full test suite passes.
* Existing working behavior has not been unintentionally broken.
* Hardware validation requirements are documented.
* The feature can be reused by the future FastAPI and graphical interface layers.
* No unnecessary console-specific coupling was introduced.
