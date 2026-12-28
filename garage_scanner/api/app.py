import asyncio
from collections.abc import Awaitable, Callable
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.websockets import WebSocketDisconnect
from pydantic import BaseModel

from garage_scanner.obd.models import ReadinessStatus
from garage_scanner.services.scanner import ScannerService, ScannerState


class ScannerStatusResponse(BaseModel):
    """Describe the current scanner connection state."""

    state: str


class SerialDeviceResponse(BaseModel):
    """Describe a serial device available to the local application."""

    port: str
    description: str
    hardware_id: str


class SensorReadingResponse(BaseModel):
    """Represent one decoded sensor reading returned by the local API."""

    pid: int
    name: str
    value: int | float
    unit: str


class OxygenSensorReadingResponse(BaseModel):
    """Represent a conventional oxygen-sensor reading returned by the API."""

    pid: int
    bank: int
    sensor: int
    name: str
    voltage: float | None
    short_term_fuel_trim: float | None
    status: str
    raw_response: str | None
    error: str | None
    location_confirmed: bool | None
    presence_response: str | None


class ReadinessMonitorResponse(BaseModel):
    """Represent one OBD readiness monitor returned by the API."""

    name: str
    supported: bool
    complete: bool | None


class ReadinessStatusResponse(BaseModel):
    """Represent one OBD readiness status report returned by the API."""

    mil_on: bool
    diagnostic_trouble_code_count: int
    ignition_type: str
    monitors: list[ReadinessMonitorResponse]


class ReadinessResponse(BaseModel):
    """Represent standard readiness reports available from the vehicle."""

    since_clear: ReadinessStatusResponse
    current_drive: ReadinessStatusResponse | None


class VehicleResponse(BaseModel):
    """Represent vehicle identity information available through standard OBD."""

    vin: str | None


class VehicleInformationResponse(BaseModel):
    """Represent the standard Mode 09 information available from the vehicle."""

    vin: str | None
    calibration_ids: list[str]
    calibration_verification_numbers: list[str]


class AdapterDiagnosticsResponse(BaseModel):
    """Represent the active adapter and standard vehicle communication link."""

    adapter_identity: str
    protocol_description: str
    protocol_number: str


class FreezeFrameResponse(BaseModel):
    """Represent the available DTC-triggered freeze-frame snapshot."""

    dtc: str | None
    readings: list[SensorReadingResponse]


class LiveDataStreamRequest(BaseModel):
    """Configure the PID selection and interval of a live-data stream."""

    pids: list[int]
    interval: float = 0.5

class ClearDtcRequest(BaseModel):
    confirmation: str


def create_app(scanner_service: ScannerService | None = None) -> FastAPI:
    """Create the local Garage Scanner FastAPI application."""

    app = FastAPI(title="Garage Scanner", version="0.1.0")
    app.state.scanner_service = scanner_service or ScannerService()
    static_directory = Path(__file__).parent.parent / "web" / "static"

    @app.middleware("http")
    async def disable_interface_cache(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        """Keep the local interface synchronized with the running backend."""

        response = await call_next(request)
        if request.url.path == "/" or request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/status", response_model=ScannerStatusResponse)
    def get_status(request: Request) -> ScannerStatusResponse:
        service = _get_scanner_service(request)
        return ScannerStatusResponse(state=service.state.value)

    @app.get("/api/devices", response_model=list[SerialDeviceResponse])
    def get_devices(request: Request) -> list[SerialDeviceResponse]:
        service = _get_scanner_service(request)
        return [
            SerialDeviceResponse(
                port=device.port,
                description=device.description,
                hardware_id=device.hardware_id,
            )
            for device in service.list_devices()
        ]

    @app.post("/api/connect", response_model=ScannerStatusResponse)
    def connect(request: Request) -> ScannerStatusResponse:
        service = _get_scanner_service(request)

        if service.state is ScannerState.READY:
            return ScannerStatusResponse(state=service.state.value)

        try:
            service.connect()
        except Exception as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

        return ScannerStatusResponse(state=service.state.value)

    @app.post("/api/disconnect", response_model=ScannerStatusResponse)
    def disconnect(request: Request) -> ScannerStatusResponse:
        service = _get_scanner_service(request)
        service.disconnect()

        return ScannerStatusResponse(state=service.state.value)

    @app.get("/api/live-data", response_model=list[SensorReadingResponse])
    def get_live_data(
        request: Request,
        pids: list[int] = Query(min_length=1),
    ) -> list[SensorReadingResponse]:
        service = _get_scanner_service(request)

        try:
            readings = service.read_live_data(pids)
        except Exception as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

        return [
            SensorReadingResponse(
                pid=reading.pid,
                name=reading.name,
                value=reading.value,
                unit=reading.unit,
            )
            for reading in readings
        ]

    @app.get(
        "/api/oxygen-sensors",
        response_model=list[OxygenSensorReadingResponse],
    )
    def get_oxygen_sensors(
        request: Request,
        pids: list[int] = Query(min_length=1),
    ) -> list[OxygenSensorReadingResponse]:
        """Return selected conventional oxygen-sensor readings."""

        service = _get_scanner_service(request)

        try:
            readings = service.read_conventional_oxygen_sensors(pids)
        except Exception as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

        return [
            OxygenSensorReadingResponse(
                pid=reading.pid,
                bank=reading.bank,
                sensor=reading.sensor,
                name=reading.name,
                voltage=reading.voltage,
                short_term_fuel_trim=reading.short_term_fuel_trim,
                status=reading.status,
                raw_response=reading.raw_response,
                error=reading.error,
                location_confirmed=reading.location_confirmed,
                presence_response=reading.presence_response,
            )
            for reading in readings
        ]

    @app.get("/api/readiness", response_model=ReadinessResponse)
    def get_readiness(request: Request) -> ReadinessResponse:
        """Return standard OBD readiness monitor reports."""

        service = _get_scanner_service(request)

        try:
            since_clear, current_drive = service.read_readiness_status()
        except Exception as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

        return ReadinessResponse(
            since_clear=_serialize_readiness_status(since_clear),
            current_drive=(
                _serialize_readiness_status(current_drive)
                if current_drive is not None
                else None
            ),
        )

    @app.get("/api/vehicle", response_model=VehicleResponse)
    def get_vehicle(request: Request) -> VehicleResponse:
        """Return the vehicle VIN when it is available through Mode 09."""

        service = _get_scanner_service(request)

        try:
            vin = service.read_vehicle_identification_number()
        except Exception as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

        return VehicleResponse(vin=vin)

    @app.get(
        "/api/vehicle-information",
        response_model=VehicleInformationResponse,
    )
    def get_vehicle_information(request: Request) -> VehicleInformationResponse:
        """Return standard Mode 09 identity and calibration information."""

        service = _get_scanner_service(request)

        try:
            information = service.read_vehicle_information()
        except Exception as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

        return VehicleInformationResponse(
            vin=information.vin,
            calibration_ids=list(information.calibration_ids),
            calibration_verification_numbers=list(
                information.calibration_verification_numbers
            ),
        )

    @app.get(
        "/api/adapter-diagnostics",
        response_model=AdapterDiagnosticsResponse,
    )
    def get_adapter_diagnostics(request: Request) -> AdapterDiagnosticsResponse:
        """Return adapter identity and the protocol selected for the vehicle."""

        service = _get_scanner_service(request)

        try:
            diagnostics = service.read_adapter_diagnostics()
        except Exception as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

        return AdapterDiagnosticsResponse(
            adapter_identity=diagnostics.adapter_identity,
            protocol_description=diagnostics.protocol_description,
            protocol_number=diagnostics.protocol_number,
        )

    @app.get("/api/freeze-frame", response_model=FreezeFrameResponse)
    def get_freeze_frame(request: Request) -> FreezeFrameResponse:
        """Return the current OBD-II freeze-frame snapshot when available."""

        service = _get_scanner_service(request)

        try:
            trouble_code, readings = service.read_freeze_frame()
        except Exception as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

        return FreezeFrameResponse(
            dtc=trouble_code.code if trouble_code is not None else None,
            readings=[
                SensorReadingResponse(
                    pid=reading.pid,
                    name=reading.name,
                    value=reading.value,
                    unit=reading.unit,
                )
                for reading in readings
            ],
        )

    @app.get("/api/dtcs")
    def get_dtcs(request: Request) -> dict[str, list[str]]:
        service = _get_scanner_service(request)
        try:
            groups = service.read_diagnostic_trouble_codes()
        except Exception as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        return {name: [dtc.code for dtc in codes] for name, codes in groups.items()}

    @app.post("/api/dtcs/clear", response_model=ScannerStatusResponse)
    def clear_dtcs(request: Request, body: ClearDtcRequest) -> ScannerStatusResponse:
        if body.confirmation != "CLEAR":
            raise HTTPException(status_code=400, detail="Explicit CLEAR confirmation is required.")
        service = _get_scanner_service(request)
        try:
            service.clear_diagnostic_trouble_codes()
        except Exception as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        return ScannerStatusResponse(state=service.state.value)

    @app.websocket("/ws/live-data")
    async def stream_live_data(websocket: WebSocket) -> None:
        await websocket.accept()

        try:
            configuration = LiveDataStreamRequest.model_validate(
                await websocket.receive_json()
            )
            if not configuration.pids:
                await websocket.close(code=1008, reason="At least one PID is required.")
                return
            if configuration.interval < 0.1:
                await websocket.close(code=1008, reason="Interval must be at least 0.1.")
                return

            service = _get_scanner_service(websocket)
            while True:
                try:
                    readings = await asyncio.to_thread(
                        service.read_live_data,
                        configuration.pids,
                    )
                except Exception as error:
                    await websocket.send_json({"error": str(error)})
                    await asyncio.sleep(configuration.interval)
                    continue
                await websocket.send_json({
                    "readings": [
                        SensorReadingResponse(
                            pid=reading.pid,
                            name=reading.name,
                            value=reading.value,
                            unit=reading.unit,
                        ).model_dump()
                        for reading in readings
                    ]
                })
                await asyncio.sleep(configuration.interval)
        except (WebSocketDisconnect, RuntimeError):
            return

    @app.get("/", include_in_schema=False)
    def get_web_interface() -> FileResponse:
        return FileResponse(static_directory / "index.html")

    app.mount("/static", StaticFiles(directory=static_directory), name="static")
    return app


def _get_scanner_service(request: Request | WebSocket) -> ScannerService:
    """Return the scanner service configured for this application instance."""

    return request.app.state.scanner_service


def _serialize_readiness_status(status: ReadinessStatus) -> ReadinessStatusResponse:
    """Convert a domain readiness status into its API response model."""

    return ReadinessStatusResponse(
        mil_on=status.mil_on,
        diagnostic_trouble_code_count=status.diagnostic_trouble_code_count,
        ignition_type=status.ignition_type,
        monitors=[
            ReadinessMonitorResponse(
                name=monitor.name,
                supported=monitor.supported,
                complete=monitor.complete,
            )
            for monitor in status.monitors
        ],
    )
