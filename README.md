# Garage Scanner

An offline-first automotive diagnostic application built with Python, FastAPI, and ELM327-compatible OBD-II adapters.

Garage Scanner turns raw vehicle diagnostic responses into meaningful sensor readings, fault codes, and emission-monitor information through a local browser interface (Gravitar). It is designed as a reusable diagnostic platform, rather than a collection of vehicle-specific scripts.

**Project status:** Work in progress. The standard OBD-II diagnostic engine, local API, and browser interface are implemented. Advanced diagnostics and persistent session recording are planned.

## Features

- **Adapter communication:** USB serial device detection, ELM327 initialization, automatic protocol selection, timeouts, and bounded connection retries.
- **Live data:** Engine RPM, coolant temperature, vehicle speed, engine load, intake air temperature, mass air flow, and throttle position, with real-time WebSocket updates.
- **Oxygen sensors:** Conventional oxygen-sensor voltage and short-term fuel trim, with supported-PID and sensor-presence checks.
- **Trouble codes (DTCs):** Read stored, pending, and permanent codes; clear supported codes only after explicit confirmation.
- **Freeze-frame data:** Retrieve the diagnostic snapshot associated with a fault when available.
- **Readiness monitors:** Inspect emissions-monitor support and completion status.
- **Vehicle information:** Retrieve VIN, calibration IDs, and calibration verification numbers when supported.
- **Local interface:** Browser-based dashboard with connection status, diagnostic views, sensor selection, and light/dark themes.

Available diagnostic data depends on the vehicle, ECU, and adapter.

## Architecture

```mermaid
flowchart TD
    UI["Local web interface · HTML, CSS, JavaScript"]
    API["FastAPI · REST & WebSockets"]
    Service["ScannerService · orchestration & command locking"]
    OBD["OBD-II engine · parsers, PID registry & domain models"]
    ELM["ELM327 · command and response transport"]
    Serial["SerialManager · pySerial"]
    Vehicle["USB adapter → vehicle ECU"]

    UI <-->|HTTP / WebSocket| API
    API <--> Service
    Service <--> OBD
    Service <--> ELM
    ELM <--> Serial
    Serial <--> Vehicle
```

### Engineering decisions

| Decision | Rationale |
| --- | --- |
| Layered architecture | Separate hardware communication, protocol decoding, application services, and presentation. |
| Registry-based PID decoding | Add standard sensors through metadata and decoder functions instead of expanding conditional chains. |
| Dependency injection | Replace serial hardware and adapter instances with mocks for deterministic tests. |
| Typed domain models | Represent decoded readings, diagnostic results, and monitoring samples independently of the UI. |
| Serialized diagnostic commands | Use a reentrant lock in the scanner service to avoid overlapping diagnostic queries on the shared serial connection. |
| WebSocket streaming | Deliver live sensor readings to the browser without blocking the asynchronous server on serial reads. |
| Local-first operation | Keep diagnostic processing on the host; no cloud service or external API is required at runtime. |

## Technology stack

- **Python 3.12+** — diagnostic engine and application services
- **FastAPI, Pydantic, Uvicorn** — local REST API and WebSockets
- **pySerial** — USB serial communication
- **HTML, CSS, JavaScript** — browser interface without a frontend build step
- **pytest, HTTPX** — parser, transport, service, and API tests
- **setuptools** — packaging and CLI entry point

## Getting started

### 1. Install

From the repository root:

```bash
python3.12 -m venv .venv
source .venv/bin/activate  # macOS / Linux
python -m pip install -e ".[dev]"
```

Alternatively, use Conda:

```bash
conda create -n garage-env python=3.12
conda activate garage-env
python -m pip install -e ".[dev]"
```

### 2. Start the web application

```bash
python -m uvicorn garage_scanner.api:create_app --factory --host 127.0.0.1 --port 8000
```

Open:

- [http://127.0.0.1:8000](http://127.0.0.1:8000) — diagnostic dashboard (currently in Spanish)
- [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) — interactive OpenAPI documentation

The server and interface can be opened without hardware. A compatible adapter and vehicle are required to retrieve actual diagnostic readings.

### 3. Connect a vehicle (optional for code review)

1. Connect an ELM327-compatible USB serial adapter to the vehicle's OBD-II port and the host computer.
2. With the vehicle safely parked and the ignition in the appropriate position, open the local dashboard.
3. Select **Conectar adaptador** to initialize the connection.
4. Select a diagnostic view and start reading data.

USB chipset detection includes CH340, FTDI, CP2102, and Prolific devices. Compatibility also depends on the adapter firmware, serial settings, and vehicle protocol. The default serial baud rate is 38,400.

### Development CLI

The CLI provides an alternative interface for hardware validation:

```bash
garage-scanner
```

## Try the diagnostic engine without hardware

The OBD-II parsing layer can be used independently of the adapter, API, and browser.

For example, this sample Mode 01 response represents an engine speed of 750 RPM:

```python
from garage_scanner.obd import parse_live_data

reading = parse_live_data("410C0BB8", pid=0x0C)

print(f"{reading.name}: {reading.value} {reading.unit}")
# Engine speed: 750.0 rpm
```

This example illustrates how hexadecimal protocol data is transformed into a typed domain object. It uses a sample response, not a live vehicle connection.

## API overview

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/status` | Scanner connection state |
| GET | `/api/devices` | Available serial devices |
| POST | `/api/connect` | Detect and initialize the adapter |
| POST | `/api/disconnect` | Close the connection |
| GET | `/api/live-data?pids=12` | Read selected Mode 01 PIDs (decimal API values) |
| GET | `/api/oxygen-sensors?pids=20` | Read selected conventional oxygen sensors |
| GET | `/api/dtcs` | Stored, pending, and permanent DTCs |
| GET | `/api/freeze-frame` | DTC-triggered snapshot |
| GET | `/api/readiness` | Emissions-monitor status |
| GET | `/api/vehicle-information` | VIN and calibration information |
| GET | `/api/adapter-diagnostics` | Adapter identity and active protocol |
| WS | `/ws/live-data` | Continuous updates for selected PIDs |

To check the server without a vehicle:

```bash
curl http://127.0.0.1:8000/api/status
# {"state":"disconnected"}
```

Most diagnostic endpoints require an initialized adapter. The complete REST API schema is available in the interactive documentation.

## Project structure

```text
garage-scanner/
├── garage_scanner/
│   ├── api/               # FastAPI application and WebSocket endpoint
│   ├── services/          # Scanner lifecycle and diagnostic orchestration
│   ├── monitoring/        # Polling, timestamped samples and in-memory statistics
│   ├── obd/               # Protocol parsers, PID registry and models
│   ├── web/static/        # Local browser interface
│   ├── elm327.py          # Adapter commands and responses
│   ├── serial_manager.py  # Serial device discovery and connection
│   └── cli.py             # Development command-line interface
├── tests/                # Automated tests with mocked hardware
├── main.py
└── pyproject.toml
```

## Testing

Run the complete test suite:

```bash
python -m pytest
```

Run focused tests for protocol decoding or the local API:

```bash
python -m pytest tests/test_obd_live_data.py tests/test_obd_dtc.py
python -m pytest tests/test_api.py
```

The tests cover PID conversion formulas, response normalization, malformed responses, trouble-code decoding, serial connection failures, readiness monitors, vehicle information, monitoring statistics, and REST/WebSocket behavior.

Tests use mocked hardware and predefined protocol responses, so reviewers do not need a USB adapter or vehicle to run them.

The diagnostic core has also been exercised with a real ELM327-compatible USB adapter on a 1998 Ford Explorer. Live sensor availability and protocol behavior can vary across vehicles.

## Roadmap

- [x] Standard OBD-II communication and diagnostic parsing
- [x] Local REST API and WebSocket live-data streaming
- [x] Browser-based diagnostic interface
- [x] In-memory monitoring samples and statistical aggregation
- [ ] Integrate monitoring session statistics into the web interface
- [ ] Add persistent session storage and historical measurements
- [ ] Add CSV export and real-time charts
- [ ] Add a simulated adapter mode for hardware-free interactive demos
- [ ] Extend manufacturer-specific diagnostics, starting with Ford

## Safety and scope

Garage Scanner is intended for local diagnostic use. It performs read-only diagnostics by default. Clearing DTCs requires an explicit confirmation because it can erase diagnostic context and reset readiness monitors.

The application does not currently implement manufacturer-specific ABS, airbag, or actuator-control diagnostics. Keep the local server bound to the loopback address; the current application is not intended to be exposed as a public, multi-user service.
