from typing import Any

from storage.models import Hub
from storage.repository import TransitRepository

from backend.models import MODE_FRICTION, TransportVehicle, VehicleFactory


def _local_rank_score(vehicle: TransportVehicle, preference: str) -> float:
    """Compute Section 4.5 local segment ranking score (lower is better)."""
    if preference == "fastest":
        return float(vehicle.duration_mins) + vehicle.get_expected_wait_mins()
    if preference == "cheapest":
        return float(vehicle.cost_usd)
    if preference == "balanced":
        friction = MODE_FRICTION.get(vehicle.mode, 10.0)
        return (vehicle.duration_mins * 0.5) + (vehicle.cost_usd * 1.2) + friction
    raise ValueError(f"Unsupported ranking preference: {preference!r}")


class WorldTransportGraph:
    """In-memory multi-modal transport graph backed by TransitRepository."""

    def __init__(self, repo: TransitRepository) -> None:
        self.repo = repo
        self._hubs: dict[str, Hub] = {}
        self._adj: dict[str, list[TransportVehicle]] = {}
        self.load_from_repository()

    def load_from_repository(self) -> None:
        """Load active hubs and legs from the repository into memory."""
        hubs, active_legs = self.repo.load_active_graph_snapshot()
        self._hubs = {hub.id: hub for hub in hubs}
        # Each hub is initialized with an empty adjacency list
        self._adj = {hub.id: [] for hub in hubs}

        for leg in active_legs:
            # Append this vehicle to an adjacency list the source hub (vertex)
            vehicle = VehicleFactory.create_from_leg(leg)
            self._adj.setdefault(leg.origin_hub_id, []).append(vehicle)

    def get_hub(self, hub_id: str) -> Hub | None:
        return self._hubs.get(hub_id)

    def get_outgoing_vehicles(self, hub_id: str) -> list[TransportVehicle]:
        return self._adj.get(hub_id, [])

    def add_hub_from_payload(self, payload: dict[str, Any]) -> tuple[Hub, int]:
        """Persist a new hub (with auto walk_transfers) and refresh the graph."""
        before_walk_count = sum(
            1
            for legs in self._adj.values()
            for v in legs
            if v.mode == "walk_transfer"
        )
        hub = self.repo.add_hub(payload)
        self.load_from_repository()
        after_walk_count = sum(
            1
            for legs in self._adj.values()
            for v in legs
            if v.mode == "walk_transfer"
        )
        return hub, max(0, after_walk_count - before_walk_count)

    def add_leg_from_payload(self, payload: dict[str, Any]) -> TransportVehicle:
        """Persist a new transport leg and add it to the in-memory adjacency list."""
        leg = self.repo.add_transport_leg(payload)
        vehicle = VehicleFactory.create_from_leg(leg)
        if leg.is_active:
            self._adj.setdefault(leg.origin_hub_id, []).append(vehicle)
        return vehicle

    def get_sorted_outgoing(
        self, hub_id: str, preference: str = "balanced"
    ) -> list[TransportVehicle]:
        """Return a new list of outgoing vehicles from hub_id sorted by local ranking.

        Uses Python's ``sorted()`` with a 4-tuple ``key``:
        (_local_rank_score(v, preference), v.duration_mins, v.cost_usd, v.id).
        Because Python compares tuples lexicographically left-to-right, legs are
        ordered by lowest score first, then shorter duration, then lower cost,
        and finally unique ``v.id`` for a 100% deterministic tie-breaker.
        """
        vehicles = self._adj.get(hub_id, [])
        return sorted(
            vehicles,
            key=lambda v: (
                _local_rank_score(v, preference),
                v.duration_mins,
                v.cost_usd,
                v.id,
            ),
        )

    def get_direct_options_between(
        self,
        origin_hub_id: str,
        destination_hub_id: str,
        preference: str = "balanced",
    ) -> list[dict[str, Any]]:
        """Return ranked direct transport options between two hubs."""
        sorted_outgoing = self.get_sorted_outgoing(origin_hub_id, preference)
        direct = [
            v for v in sorted_outgoing if v.destination_hub_id == destination_hub_id
        ]
        return [
            {
                "rank": idx,
                "rank_score": round(_local_rank_score(v, preference), 4),
                "leg": v.to_dict(),
            }
            for idx, v in enumerate(direct, start=1)
        ]
