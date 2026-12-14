import pytest

from storage.models import Hub, TransportLeg
from backend.models import (
    Airplane,
    Bus,
    Train,
    VehicleFactory,
    WalkTransfer,
)


def _make_hub(buffer_mins: int = 15) -> Hub:
    return Hub(
        id="hub_test",
        name="Test Hub",
        city="Test City",
        country="Israel",
        hub_type="multimodal_hub",
        latitude=32.0,
        longitude=34.8,
        min_transfer_buffer_mins=buffer_mins,
    )


def _make_leg(mode: str, frequency_mins: int | None = None) -> TransportLeg:
    return TransportLeg(
        id=f"leg_{mode}",
        origin_hub_id="hub_a",
        destination_hub_id="hub_b",
        mode=mode,  # type: ignore[arg-type]
        carrier_or_line="Test Line",
        duration_mins=60,
        distance_km=50.0,
        cost_usd=20.0,
        frequency_mins=frequency_mins,
    )


def test_vehicle_factory_creates_expected_subclasses() -> None:
    assert isinstance(VehicleFactory.create_from_leg(_make_leg("bus")), Bus)
    assert isinstance(VehicleFactory.create_from_leg(_make_leg("train")), Train)
    assert isinstance(VehicleFactory.create_from_leg(_make_leg("flight")), Airplane)
    assert isinstance(
        VehicleFactory.create_from_leg(_make_leg("walk_transfer")), WalkTransfer
    )


def test_transfer_penalties_respect_hub_buffer() -> None:
    hub_small = _make_hub(buffer_mins=5)
    hub_airport = _make_hub(buffer_mins=120)

    assert Bus(_make_leg("bus")).get_transfer_penalty_mins(hub_small) == 10
    assert Train(_make_leg("train")).get_transfer_penalty_mins(hub_small) == 20
    assert Airplane(_make_leg("flight")).get_transfer_penalty_mins(hub_small) == 90
    assert Airplane(_make_leg("flight")).get_transfer_penalty_mins(hub_airport) == 120
    assert WalkTransfer(_make_leg("walk_transfer")).get_transfer_penalty_mins(hub_airport) == 0


def test_calculate_edge_weight_preferences() -> None:
    hub = _make_hub(buffer_mins=10)
    bus = Bus(_make_leg("bus", frequency_mins=20))

    # fastest without transfer: 60 + (20 / 2) = 70.0
    assert bus.calculate_edge_weight("fastest", is_transfer=False, origin_hub=hub) == pytest.approx(70.0)
    # fastest with transfer: 60 + 10 + 10 = 80.0
    assert bus.calculate_edge_weight("fastest", is_transfer=True, origin_hub=hub) == pytest.approx(80.0)
    # cheapest: 20.0 + 1e-4 * 60
    assert bus.calculate_edge_weight("cheapest", is_transfer=True, origin_hub=hub) == pytest.approx(20.006)
    # balanced without transfer: 60 * 0.5 + 20 * 1.2 + 10 = 64.0
    assert bus.calculate_edge_weight("balanced", is_transfer=False, origin_hub=hub) == pytest.approx(64.0)
