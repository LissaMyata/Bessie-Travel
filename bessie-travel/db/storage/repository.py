"""In-memory indexed repository with referential integrity and spatial queries."""

from __future__ import annotations

import math
from collections import defaultdict
from pathlib import Path
from typing import Any

from storage.json_store import JsonStore
from storage.models import (
    SCHEMA_VERSION,
    Hub,
    TransitNetworkDocument,
    TransportLeg,
    bounding_box_deg,
    generate_id,
    haversine_km,
)

DEFAULT_WALK_RADIUS_KM = 2.0
DEFAULT_WALK_SPEED_KMH = 5.0


class TransitRepository:
    """Thread-safe repository managing hubs, legs, spatial queries, and JSON persistence."""

    def __init__(
        self,
        store: JsonStore | str | Path = "data/transit_network.json",
        *,
        walk_radius_km: float = DEFAULT_WALK_RADIUS_KM,
        walk_speed_kmh: float = DEFAULT_WALK_SPEED_KMH,
    ) -> None:
        self._store = store if isinstance(store, JsonStore) else JsonStore(store)
        self._lock = self._store.lock
        self._walk_radius_km = walk_radius_km
        self._walk_speed_kmh = walk_speed_kmh

        self._hubs_by_id: dict[str, Hub] = {}
        self._legs_by_id: dict[str, TransportLeg] = {}
        self._outgoing_legs_by_hub: dict[str, list[TransportLeg]] = defaultdict(list)
        self._incoming_legs_by_hub: dict[str, list[TransportLeg]] = defaultdict(list)

        self.reload()

    @property
    def store(self) -> JsonStore:
        """Return the underlying JsonStore instance."""
        return self._store

    def reload(self) -> None:
        """Reload the JSON store from disk and rebuild all in-memory indexes."""
        with self._lock:
            doc = self._store.load()
            self._rebuild_indexes(doc.hubs, doc.transport_legs)

    def _rebuild_indexes(
        self, hubs: list[Hub], legs: list[TransportLeg]
    ) -> None:
        """Populate in-memory hash indexes while validating uniqueness and FKs."""
        new_hubs: dict[str, Hub] = {}
        for hub in hubs:
            if hub.id in new_hubs:
                raise ValueError(f"Duplicate hub id '{hub.id}' in storage.")
            new_hubs[hub.id] = hub

        new_legs: dict[str, TransportLeg] = {}
        new_outgoing: dict[str, list[TransportLeg]] = defaultdict(list)
        new_incoming: dict[str, list[TransportLeg]] = defaultdict(list)

        for leg in legs:
            if leg.id in new_legs:
                raise ValueError(f"Duplicate transport leg id '{leg.id}' in storage.")
            if leg.origin_hub_id not in new_hubs:
                raise ValueError(
                    f"Leg '{leg.id}' references missing origin_hub_id '{leg.origin_hub_id}'."
                )
            if leg.destination_hub_id not in new_hubs:
                raise ValueError(
                    f"Leg '{leg.id}' references missing destination_hub_id '{leg.destination_hub_id}'."
                )
            new_legs[leg.id] = leg
            new_outgoing[leg.origin_hub_id].append(leg)
            new_incoming[leg.destination_hub_id].append(leg)

        self._hubs_by_id = new_hubs
        self._legs_by_id = new_legs
        self._outgoing_legs_by_hub = new_outgoing
        self._incoming_legs_by_hub = new_incoming

    def _persist_locked(self, *, create_backup: bool = True) -> None:
        """Serialize current in-memory indexes and flush atomically to disk."""
        doc = TransitNetworkDocument(
            schema_version=SCHEMA_VERSION,
            hubs=list(self._hubs_by_id.values()),
            transport_legs=list(self._legs_by_id.values()),
        )
        self._store.save(doc, create_backup=create_backup)

    # ------------------------------------------------------------------
    # Read / Query Operations
    # ------------------------------------------------------------------

    def get_hub(self, hub_id: str) -> Hub | None:
        """Return a Hub by ID, or None if not found."""
        with self._lock:
            return self._hubs_by_id.get(hub_id)

    def get_leg(self, leg_id: str) -> TransportLeg | None:
        """Return a TransportLeg by ID, or None if not found."""
        with self._lock:
            return self._legs_by_id.get(leg_id)

    def list_hubs(self) -> list[Hub]:
        """Return a shallow copy of all hubs."""
        with self._lock:
            return list(self._hubs_by_id.values())

    def list_legs(self) -> list[TransportLeg]:
        """Return a shallow copy of all transport legs."""
        with self._lock:
            return list(self._legs_by_id.values())

    def get_outgoing_legs(
        self, hub_id: str, *, active_only: bool = True
    ) -> list[TransportLeg]:
        """Return outgoing legs from `hub_id` in O(1) index lookup."""
        with self._lock:
            legs = self._outgoing_legs_by_hub.get(hub_id, [])
            if active_only:
                return [leg for leg in legs if leg.is_active]
            return list(legs)

    def find_nearby_hubs(
        self, lat: float, lon: float, radius_km: float
    ) -> list[tuple[Hub, float]]:
        """Find hubs within `radius_km` of (lat, lon), sorted by Haversine distance.

        Uses a fast latitude/longitude bounding-box degree filter before computing
        exact Haversine distances.
        """
        if not (-90.0 <= lat <= 90.0):
            raise ValueError(f"'lat' must be in [-90, 90], got {lat}.")
        if not (-180.0 <= lon <= 180.0):
            raise ValueError(f"'lon' must be in [-180, 180], got {lon}.")
        if radius_km < 0.0:
            raise ValueError(f"'radius_km' must be >= 0, got {radius_km}.")

        min_lat, max_lat, min_lon, max_lon = bounding_box_deg(lat, lon, radius_km)
        wraps_west = min_lon < -180.0
        wraps_east = max_lon > 180.0

        matches: list[tuple[Hub, float]] = []
        with self._lock:
            for hub in self._hubs_by_id.values():
                if not (min_lat <= hub.latitude <= max_lat):
                    continue

                if not (wraps_west or wraps_east):
                    if not (min_lon <= hub.longitude <= max_lon):
                        continue
                else:
                    in_main = max(-180.0, min_lon) <= hub.longitude <= min(180.0, max_lon)
                    in_west = wraps_west and hub.longitude >= (min_lon + 360.0)
                    in_east = wraps_east and hub.longitude <= (max_lon - 360.0)
                    if not (in_main or in_west or in_east):
                        continue

                dist_km = haversine_km(lat, lon, hub.latitude, hub.longitude)
                if dist_km <= radius_km:
                    matches.append((hub, round(dist_km, 3)))

        matches.sort(key=lambda item: (item[1], item[0].id))
        return matches

    def load_active_graph_snapshot(self) -> tuple[list[Hub], list[TransportLeg]]:
        """Return immutable copies of all hubs and active legs for the A* engine."""
        with self._lock:
            hubs = list(self._hubs_by_id.values())
            active_legs = [
                leg
                for leg in self._legs_by_id.values()
                if leg.is_active
                and leg.origin_hub_id in self._hubs_by_id
                and leg.destination_hub_id in self._hubs_by_id
            ]
            return hubs, active_legs

    # ------------------------------------------------------------------
    # Write / Mutation Operations
    # ------------------------------------------------------------------

    def add_hub(
        self,
        hub_data: Hub | dict[str, Any],
        *,
        auto_walk_transfers: bool = True,
        persist: bool = True,
    ) -> Hub:
        """Validate and insert a Hub, auto-creating bidirectional walk_transfer legs
        to any existing hubs within `walk_radius_km` (default 2.0 km at 5 km/h).
        """
        if isinstance(hub_data, Hub):
            hub = hub_data
        elif isinstance(hub_data, dict):
            payload = dict(hub_data)
            if not payload.get("id"):
                payload["id"] = generate_id("hub")
            hub = Hub.from_dict(payload)
        else:
            raise ValueError("hub_data must be a Hub instance or dictionary.")

        with self._lock:
            if hub.id in self._hubs_by_id:
                raise ValueError(f"Hub with id '{hub.id}' already exists.")

            nearby = (
                self.find_nearby_hubs(hub.latitude, hub.longitude, self._walk_radius_km)
                if auto_walk_transfers
                else []
            )

            created_walk_legs: list[TransportLeg] = []
            for neighbor, dist_km in nearby:
                walk_mins = max(
                    1, math.ceil((dist_km / self._walk_speed_kmh) * 60.0)
                )
                for src, dst in ((hub.id, neighbor.id), (neighbor.id, hub.id)):
                    leg_id = f"walk_{src}__{dst}"
                    if leg_id in self._legs_by_id:
                        leg_id = generate_id("walk")
                    created_walk_legs.append(
                        TransportLeg(
                            id=leg_id,
                            origin_hub_id=src,
                            destination_hub_id=dst,
                            mode="walk_transfer",
                            carrier_or_line="Walk Transfer",
                            departure_time_utc=None,
                            duration_mins=walk_mins,
                            distance_km=dist_km,
                            cost_usd=0.0,
                            frequency_mins=None,
                            is_active=True,
                        )
                    )

            # Mutate in-memory indexes, then persist; rollback on disk failure.
            self._hubs_by_id[hub.id] = hub
            for walk_leg in created_walk_legs:
                self._legs_by_id[walk_leg.id] = walk_leg
                self._outgoing_legs_by_hub[walk_leg.origin_hub_id].append(walk_leg)
                self._incoming_legs_by_hub[walk_leg.destination_hub_id].append(walk_leg)

            if persist:
                try:
                    self._persist_locked()
                except Exception:
                    self._rollback_hub_insert(hub.id, created_walk_legs)
                    raise

            return hub

    def _rollback_hub_insert(
        self, hub_id: str, created_legs: list[TransportLeg]
    ) -> None:
        self._hubs_by_id.pop(hub_id, None)
        for leg in created_legs:
            self._remove_leg_from_indexes(leg.id)

    def add_transport_leg(
        self,
        leg_data: TransportLeg | dict[str, Any],
        *,
        persist: bool = True,
    ) -> TransportLeg:
        """Validate foreign keys, auto-calculate Haversine distance if omitted,
        and insert a directed TransportLeg.
        """
        with self._lock:
            if isinstance(leg_data, TransportLeg):
                leg = leg_data
            elif isinstance(leg_data, dict):
                payload = dict(leg_data)
                if not payload.get("id"):
                    payload["id"] = generate_id("leg")

                origin_id = payload.get("origin_hub_id", "")
                dest_id = payload.get("destination_hub_id", "")
                origin = self._hubs_by_id.get(origin_id)
                dest = self._hubs_by_id.get(dest_id)
                if origin is None:
                    raise ValueError(
                        f"Foreign key violation: origin_hub_id '{origin_id}' does not exist."
                    )
                if dest is None:
                    raise ValueError(
                        f"Foreign key violation: destination_hub_id '{dest_id}' does not exist."
                    )

                if payload.get("distance_km") is None:
                    payload["distance_km"] = haversine_km(
                        origin.latitude,
                        origin.longitude,
                        dest.latitude,
                        dest.longitude,
                    )

                leg = TransportLeg.from_dict(payload)
            else:
                raise ValueError(
                    "leg_data must be a TransportLeg instance or dictionary."
                )

            if leg.origin_hub_id not in self._hubs_by_id:
                raise ValueError(
                    f"Foreign key violation: origin_hub_id '{leg.origin_hub_id}' does not exist."
                )
            if leg.destination_hub_id not in self._hubs_by_id:
                raise ValueError(
                    f"Foreign key violation: destination_hub_id '{leg.destination_hub_id}' does not exist."
                )
            if leg.id in self._legs_by_id:
                raise ValueError(f"TransportLeg with id '{leg.id}' already exists.")

            self._legs_by_id[leg.id] = leg
            self._outgoing_legs_by_hub[leg.origin_hub_id].append(leg)
            self._incoming_legs_by_hub[leg.destination_hub_id].append(leg)

            if persist:
                try:
                    self._persist_locked()
                except Exception:
                    self._remove_leg_from_indexes(leg.id)
                    raise

            return leg

    def delete_hub(
        self,
        hub_id: str,
        *,
        cascade: bool = True,
        persist: bool = True,
    ) -> list[TransportLeg]:
        """Delete a hub by ID.

        If `cascade=True`, removes all incoming and outgoing legs referencing this hub.
        If `cascade=False`, raises ValueError if any active legs reference this hub;
        inactive legs are still cleaned up to preserve referential integrity.
        """
        with self._lock:
            hub = self._hubs_by_id.get(hub_id)
            if hub is None:
                raise ValueError(f"Hub '{hub_id}' does not exist.")

            connected_legs = list(
                {
                    leg.id: leg
                    for leg in (
                        self._outgoing_legs_by_hub.get(hub_id, [])
                        + self._incoming_legs_by_hub.get(hub_id, [])
                    )
                }.values()
            )

            if not cascade:
                active_refs = [leg.id for leg in connected_legs if leg.is_active]
                if active_refs:
                    raise ValueError(
                        f"Cannot delete hub '{hub_id}' while active legs exist: {active_refs}."
                    )

            del self._hubs_by_id[hub_id]
            for leg in connected_legs:
                self._remove_leg_from_indexes(leg.id)
            self._outgoing_legs_by_hub.pop(hub_id, None)
            self._incoming_legs_by_hub.pop(hub_id, None)

            if persist:
                try:
                    self._persist_locked()
                except Exception:
                    # Restore state if disk write failed
                    self._hubs_by_id[hub_id] = hub
                    for leg in connected_legs:
                        self._legs_by_id[leg.id] = leg
                        self._outgoing_legs_by_hub[leg.origin_hub_id].append(leg)
                        self._incoming_legs_by_hub[leg.destination_hub_id].append(leg)
                    raise

            return connected_legs

    def delete_leg(self, leg_id: str, *, persist: bool = True) -> TransportLeg:
        """Delete a single TransportLeg by ID."""
        with self._lock:
            leg = self._remove_leg_from_indexes(leg_id)
            if leg is None:
                raise ValueError(f"TransportLeg '{leg_id}' does not exist.")

            if persist:
                try:
                    self._persist_locked()
                except Exception:
                    self._legs_by_id[leg.id] = leg
                    self._outgoing_legs_by_hub[leg.origin_hub_id].append(leg)
                    self._incoming_legs_by_hub[leg.destination_hub_id].append(leg)
                    raise

            return leg

    def flush(self, *, create_backup: bool = True) -> None:
        """Explicitly persist the current in-memory state to disk."""
        with self._lock:
            self._persist_locked(create_backup=create_backup)

    def clear(self, *, persist: bool = True) -> None:
        """Remove all hubs and legs from the repository."""
        with self._lock:
            self._hubs_by_id.clear()
            self._legs_by_id.clear()
            self._outgoing_legs_by_hub.clear()
            self._incoming_legs_by_hub.clear()
            if persist:
                self._persist_locked()

    def _remove_leg_from_indexes(self, leg_id: str) -> TransportLeg | None:
        leg = self._legs_by_id.pop(leg_id, None)
        if leg is None:
            return None

        out_list = self._outgoing_legs_by_hub.get(leg.origin_hub_id)
        if out_list is not None:
            self._outgoing_legs_by_hub[leg.origin_hub_id] = [
                item for item in out_list if item.id != leg_id
            ]

        in_list = self._incoming_legs_by_hub.get(leg.destination_hub_id)
        if in_list is not None:
            self._incoming_legs_by_hub[leg.destination_hub_id] = [
                item for item in in_list if item.id != leg_id
            ]

        return leg
