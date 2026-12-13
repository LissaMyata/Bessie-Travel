"""Data models, schema validation, and geospatial helpers for the JSON transit store."""

from __future__ import annotations

import math
import re
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal, Optional

SCHEMA_VERSION = "1.0.0"
EARTH_RADIUS_KM = 6371.0088

HubType = Literal["bus_stop", "train_station", "airport", "multimodal_hub"]
TransportMode = Literal["bus", "train", "flight", "walk_transfer"]

VALID_HUB_TYPES: tuple[str, ...] = (
    "bus_stop",
    "train_station",
    "airport",
    "multimodal_hub",
)
VALID_TRANSPORT_MODES: tuple[str, ...] = (
    "bus",
    "train",
    "flight",
    "walk_transfer",
)

_HHMM_PATTERN = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
_IATA_PATTERN = re.compile(r"^[A-Z]{3}$")


def utc_now_iso() -> str:
    """Return the current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def generate_id(prefix: str) -> str:
    """Generate a short, readable unique identifier with the given prefix."""
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"'{field_name}' must be a non-empty string.")
    return value.strip()


def _require_int(value: Any, field_name: str, *, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"'{field_name}' must be an integer.")
    if value < minimum:
        raise ValueError(f"'{field_name}' must be >= {minimum}, got {value}.")
    return value


def _require_float(
    value: Any,
    field_name: str,
    *,
    minimum: float | None = None,
    maximum: float | None = None,
) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"'{field_name}' must be a number.")
    num = float(value)
    if not math.isfinite(num):
        raise ValueError(f"'{field_name}' must be a finite number.")
    if minimum is not None and num < minimum:
        raise ValueError(f"'{field_name}' must be >= {minimum}, got {num}.")
    if maximum is not None and num > maximum:
        raise ValueError(f"'{field_name}' must be <= {maximum}, got {num}.")
    return num


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in kilometers between two WGS84 coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return EARTH_RADIUS_KM * c


def bounding_box_deg(
    lat: float, lon: float, radius_km: float
) -> tuple[float, float, float, float]:
    """Return (min_lat, max_lat, min_lon, max_lon) degree bounds for a radius search.

    Note: If the search circle reaches a pole, longitude bounds span [-180, 180].
    """
    lat_delta = math.degrees(radius_km / EARTH_RADIUS_KM)
    min_lat = max(-90.0, lat - lat_delta)
    max_lat = min(90.0, lat + lat_delta)

    cos_lat = math.cos(math.radians(lat))
    if abs(lat) + lat_delta >= 89.9 or cos_lat < 1e-6:
        min_lon, max_lon = -180.0, 180.0
    else:
        lon_delta = math.degrees(radius_km / (EARTH_RADIUS_KM * cos_lat))
        min_lon = lon - lon_delta
        max_lon = lon + lon_delta

    return min_lat, max_lat, min_lon, max_lon


@dataclass(frozen=True)
class Hub:
    """Immutable representation of a transit hub (graph vertex)."""

    id: str
    name: str
    city: str
    country: str
    hub_type: HubType
    latitude: float
    longitude: float
    min_transfer_buffer_mins: int
    iata_code: Optional[str] = None
    created_at: str = field(default_factory=utc_now_iso)

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", _require_non_empty_str(self.id, "id"))
        object.__setattr__(self, "name", _require_non_empty_str(self.name, "name"))
        object.__setattr__(self, "city", _require_non_empty_str(self.city, "city"))
        object.__setattr__(self, "country", _require_non_empty_str(self.country, "country"))

        if self.iata_code is not None:
            if not isinstance(self.iata_code, str):
                raise ValueError("'iata_code' must be a 3-letter string or None.")
            code = self.iata_code.strip().upper()
            if not _IATA_PATTERN.match(code):
                raise ValueError(f"'iata_code' must be 3 uppercase letters, got '{self.iata_code}'.")
            object.__setattr__(self, "iata_code", code)

        if self.hub_type not in VALID_HUB_TYPES:
            raise ValueError(
                f"'hub_type' must be one of {VALID_HUB_TYPES}, got '{self.hub_type}'."
            )

        object.__setattr__(
            self,
            "latitude",
            _require_float(self.latitude, "latitude", minimum=-90.0, maximum=90.0),
        )
        object.__setattr__(
            self,
            "longitude",
            _require_float(self.longitude, "longitude", minimum=-180.0, maximum=180.0),
        )
        object.__setattr__(
            self,
            "min_transfer_buffer_mins",
            _require_int(
                self.min_transfer_buffer_mins, "min_transfer_buffer_mins", minimum=0
            ),
        )

        created = _require_non_empty_str(self.created_at, "created_at")
        try:
            datetime.fromisoformat(created.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError(f"'created_at' must be a valid ISO-8601 timestamp: {created}") from exc
        object.__setattr__(self, "created_at", created)

    def to_dict(self) -> dict[str, Any]:
        """Serialize this Hub to a JSON-compatible dictionary."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Hub:
        """Deserialize and validate a Hub from a dictionary."""
        if not isinstance(data, dict):
            raise ValueError("Hub payload must be a JSON object.")
        return cls(
            id=data.get("id", ""),
            name=data.get("name", ""),
            city=data.get("city", ""),
            country=data.get("country", ""),
            iata_code=data.get("iata_code"),
            hub_type=data.get("hub_type"),  # type: ignore[arg-type]
            latitude=data.get("latitude"),  # type: ignore[arg-type]
            longitude=data.get("longitude"),  # type: ignore[arg-type]
            min_transfer_buffer_mins=data.get("min_transfer_buffer_mins", 0),
            created_at=data.get("created_at") or utc_now_iso(),
        )


@dataclass(frozen=True)
class TransportLeg:
    """Immutable representation of a directed transit leg (graph edge)."""

    id: str
    origin_hub_id: str
    destination_hub_id: str
    mode: TransportMode
    carrier_or_line: str
    duration_mins: int
    distance_km: float
    cost_usd: float
    departure_time_utc: Optional[str] = None
    frequency_mins: Optional[int] = None
    is_active: bool = True

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", _require_non_empty_str(self.id, "id"))
        origin = _require_non_empty_str(self.origin_hub_id, "origin_hub_id")
        dest = _require_non_empty_str(self.destination_hub_id, "destination_hub_id")
        if origin == dest:
            raise ValueError(
                f"'destination_hub_id' must differ from 'origin_hub_id' ('{origin}')."
            )
        object.__setattr__(self, "origin_hub_id", origin)
        object.__setattr__(self, "destination_hub_id", dest)

        if self.mode not in VALID_TRANSPORT_MODES:
            raise ValueError(
                f"'mode' must be one of {VALID_TRANSPORT_MODES}, got '{self.mode}'."
            )

        object.__setattr__(
            self,
            "carrier_or_line",
            _require_non_empty_str(self.carrier_or_line, "carrier_or_line"),
        )

        if self.departure_time_utc is not None:
            if not isinstance(self.departure_time_utc, str):
                raise ValueError("'departure_time_utc' must be 'HH:MM' or None.")
            dep = self.departure_time_utc.strip()
            if not _HHMM_PATTERN.match(dep):
                raise ValueError(
                    f"'departure_time_utc' must match 24h 'HH:MM' format, got '{self.departure_time_utc}'."
                )
            object.__setattr__(self, "departure_time_utc", dep)

        object.__setattr__(
            self,
            "duration_mins",
            _require_int(self.duration_mins, "duration_mins", minimum=1),
        )
        object.__setattr__(
            self,
            "distance_km",
            round(_require_float(self.distance_km, "distance_km", minimum=0.0), 3),
        )
        object.__setattr__(
            self,
            "cost_usd",
            round(_require_float(self.cost_usd, "cost_usd", minimum=0.0), 2),
        )

        if self.frequency_mins is not None:
            object.__setattr__(
                self,
                "frequency_mins",
                _require_int(self.frequency_mins, "frequency_mins", minimum=1),
            )

        if not isinstance(self.is_active, bool):
            raise ValueError("'is_active' must be a boolean.")

    def to_dict(self) -> dict[str, Any]:
        """Serialize this TransportLeg to a JSON-compatible dictionary."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TransportLeg:
        """Deserialize and validate a TransportLeg from a dictionary."""
        if not isinstance(data, dict):
            raise ValueError("TransportLeg payload must be a JSON object.")
        return cls(
            id=data.get("id", ""),
            origin_hub_id=data.get("origin_hub_id", ""),
            destination_hub_id=data.get("destination_hub_id", ""),
            mode=data.get("mode"),  # type: ignore[arg-type]
            carrier_or_line=data.get("carrier_or_line", ""),
            departure_time_utc=data.get("departure_time_utc"),
            duration_mins=data.get("duration_mins"),  # type: ignore[arg-type]
            distance_km=data.get("distance_km"),  # type: ignore[arg-type]
            cost_usd=data.get("cost_usd"),  # type: ignore[arg-type]
            frequency_mins=data.get("frequency_mins"),
            is_active=data.get("is_active", True),
        )


@dataclass
class TransitNetworkDocument:
    """Root JSON document container for hubs and transport legs."""

    schema_version: str = SCHEMA_VERSION
    updated_at: str = field(default_factory=utc_now_iso)
    hubs: list[Hub] = field(default_factory=list)
    transport_legs: list[TransportLeg] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Serialize the full network document to a JSON-compatible dictionary."""
        return {
            "schema_version": self.schema_version,
            "updated_at": self.updated_at,
            "hubs": [hub.to_dict() for hub in self.hubs],
            "transport_legs": [leg.to_dict() for leg in self.transport_legs],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TransitNetworkDocument:
        """Deserialize and validate a TransitNetworkDocument from a dictionary."""
        if not isinstance(data, dict):
            raise ValueError("Root JSON document must be an object.")
        version = str(data.get("schema_version", SCHEMA_VERSION))
        updated_at = str(data.get("updated_at") or utc_now_iso())

        raw_hubs = data.get("hubs", [])
        raw_legs = data.get("transport_legs", [])
        if not isinstance(raw_hubs, list) or not isinstance(raw_legs, list):
            raise ValueError("'hubs' and 'transport_legs' must be JSON arrays.")

        hubs = [Hub.from_dict(item) for item in raw_hubs]
        legs = [TransportLeg.from_dict(item) for item in raw_legs]
        return cls(
            schema_version=version,
            updated_at=updated_at,
            hubs=hubs,
            transport_legs=legs,
        )
