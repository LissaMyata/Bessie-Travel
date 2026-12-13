import pytest

from backend.astar import find_best_route_astar
from backend.graph import WorldTransportGraph


def test_astar_finds_fastest_multimodal_route(seeded_graph: WorldTransportGraph) -> None:
    result = find_best_route_astar(
        seeded_graph, "hub_jrs", "hub_par", preference="fastest"
    )
    assert result["found"] is True
    assert result["origin_hub_id"] == "hub_jrs"
    assert result["destination_hub_id"] == "hub_par"
    assert len(result["best_path"]) == 3
    assert result["best_path"][0]["leg_id"] == "leg_train_jrs_tlv"
    assert result["best_path"][1]["leg_id"] == "leg_train_tlv_air"
    assert result["best_path"][2]["leg_id"] == "leg_flt_tlv_par"
    # Transfer occurs when switching from Israel Railways train to El Al flight
    assert result["transfer_count"] == 1
    assert len(result["explored_steps"]) > 0
    assert "from_coords" in result["explored_steps"][0]
    assert "to_coords" in result["explored_steps"][0]


def test_astar_finds_cheapest_route(seeded_graph: WorldTransportGraph) -> None:
    result = find_best_route_astar(
        seeded_graph, "hub_jrs", "hub_tlv", preference="cheapest"
    )
    assert result["found"] is True
    assert result["best_path"][0]["leg_id"] == "leg_bus_jrs_tlv"
    assert result["total_cost_usd"] == pytest.approx(4.5)


def test_astar_unreachable_destination(seeded_graph: WorldTransportGraph) -> None:
    result = find_best_route_astar(
        seeded_graph, "hub_jrs", "hub_isolated", preference="fastest"
    )
    assert result["found"] is False
    assert result["best_path"] == []
    assert result["total_duration_mins"] == 0


def test_astar_missing_hub_raises(seeded_graph: WorldTransportGraph) -> None:
    with pytest.raises(ValueError):
        find_best_route_astar(seeded_graph, "hub_missing", "hub_par")
