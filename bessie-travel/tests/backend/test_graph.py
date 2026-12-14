from backend.graph import WorldTransportGraph


def test_graph_loads_hubs_and_outgoing_legs(seeded_graph: WorldTransportGraph) -> None:
    assert seeded_graph.get_hub("hub_jrs") is not None
    assert seeded_graph.get_hub("hub_nonexistent") is None
    outgoing = seeded_graph.get_outgoing_vehicles("hub_jrs")
    assert len(outgoing) == 2


def test_add_hub_creates_auto_walk_transfer(seeded_graph: WorldTransportGraph) -> None:
    # Add a hub right next to hub_tlv (within 2 km)
    hub, auto_walk_count = seeded_graph.add_hub_from_payload(
        {
            "id": "hub_tlv_bus",
            "name": "Tel Aviv Central Bus",
            "city": "Tel Aviv",
            "country": "Israel",
            "hub_type": "bus_stop",
            "latitude": 32.0550,
            "longitude": 34.7850,
            "min_transfer_buffer_mins": 5,
        }
    )
    assert hub.id == "hub_tlv_bus"
    assert auto_walk_count >= 2  # bidirectional walk_transfer
    modes = {v.mode for v in seeded_graph.get_outgoing_vehicles("hub_tlv_bus")}
    assert "walk_transfer" in modes


def test_local_ranking_cheapest_vs_fastest(seeded_graph: WorldTransportGraph) -> None:
    fastest_opts = seeded_graph.get_direct_options_between(
        "hub_jrs", "hub_tlv", preference="fastest"
    )
    cheapest_opts = seeded_graph.get_direct_options_between(
        "hub_jrs", "hub_tlv", preference="cheapest"
    )

    assert len(fastest_opts) == 2
    assert fastest_opts[0]["rank"] == 1
    assert fastest_opts[0]["leg"]["id"] == "leg_train_jrs_tlv"
    assert cheapest_opts[0]["leg"]["id"] == "leg_bus_jrs_tlv"
