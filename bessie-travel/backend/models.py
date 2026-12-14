from abc import ABC, abstractmethod
from typing import Any

from storage.models import Hub, TransportLeg

MODE_FRICTION: dict[str, float] = {
    "walk_transfer": 0.0,
    "train": 5.0,
    "bus": 10.0,
    "flight": 25.0,
}


class TransportVehicle(ABC):
    """OOP wrapper around TransportLeg with transfer penalties and A* edge weights."""

    def __init__(self, leg: TransportLeg) -> None:
        self.leg = leg

    @property
    def id(self) -> str:
        return self.leg.id

    @property
    def origin_hub_id(self) -> str:
        return self.leg.origin_hub_id

    @property
    def destination_hub_id(self) -> str:
        return self.leg.destination_hub_id

    @property
    def mode(self) -> str:
        return self.leg.mode

    @property
    def carrier_or_line(self) -> str:
        return self.leg.carrier_or_line

    @property
    def duration_mins(self) -> int:
        return self.leg.duration_mins

    @property
    def distance_km(self) -> float:
        return self.leg.distance_km

    @property
    def cost_usd(self) -> float:
        return self.leg.cost_usd

    @property
    def departure_time_utc(self) -> str | None:
        return self.leg.departure_time_utc

    @property
    def frequency_mins(self) -> int | None:
        return self.leg.frequency_mins

    @property
    def is_active(self) -> bool:
        return self.leg.is_active

    @abstractmethod
    def get_transfer_penalty_mins(self, origin_hub: Hub) -> int:
        """Return transfer penalty in minutes when transferring onto this vehicle."""

    def get_expected_wait_mins(self) -> float:
        """Return half the headway if frequency_mins is set, otherwise 0.0."""
        if self.leg.frequency_mins is not None:
            return self.leg.frequency_mins / 2.0
        return 0.0

    def calculate_edge_weight(
        self, preference: str, is_transfer: bool, origin_hub: Hub
    ) -> float:
        """Calculate A* edge weight for the given routing preference."""
        transfer_penalty = (
            self.get_transfer_penalty_mins(origin_hub) if is_transfer else 0
        )

        if preference == "fastest":
            return float(self.duration_mins + transfer_penalty) + self.get_expected_wait_mins()
        if preference == "cheapest":
            return float(self.cost_usd) + (1e-4 * self.duration_mins)
        if preference == "balanced":
            friction = MODE_FRICTION.get(self.mode, 10.0)
            return (
                (self.duration_mins + transfer_penalty) * 0.5
                + (self.cost_usd * 1.2)
                + friction
            )
        raise ValueError(f"Unsupported routing preference: {preference!r}")

    def to_dict(self) -> dict[str, Any]:
        return self.leg.to_dict()


class Bus(TransportVehicle):
    def get_transfer_penalty_mins(self, origin_hub: Hub) -> int:
        return max(10, origin_hub.min_transfer_buffer_mins)


class Train(TransportVehicle):
    def get_transfer_penalty_mins(self, origin_hub: Hub) -> int:
        return max(20, origin_hub.min_transfer_buffer_mins)


class Airplane(TransportVehicle):
    def get_transfer_penalty_mins(self, origin_hub: Hub) -> int:
        return max(90, origin_hub.min_transfer_buffer_mins)


class WalkTransfer(TransportVehicle):
    def get_transfer_penalty_mins(self, origin_hub: Hub) -> int:
        return 0


class VehicleFactory:
    """Factory to instantiate the appropriate TransportVehicle subclass from a TransportLeg."""

    _MODE_MAP: dict[str, type[TransportVehicle]] = {
        "bus": Bus,
        "train": Train,
        "flight": Airplane,
        "walk_transfer": WalkTransfer,
    }

    @staticmethod
    def create_from_leg(leg: TransportLeg) -> TransportVehicle:
        vehicle_cls = VehicleFactory._MODE_MAP.get(leg.mode)
        if vehicle_cls is None:
            raise ValueError(f"Unsupported transport mode: {leg.mode!r}")
        return vehicle_cls(leg)
