"""Unit tests for the JSON persistence, validation, spatial indexing, and seeding layer."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
from pathlib import Path

from storage.models import Hub, TransportLeg, haversine_km
from storage.repository import TransitRepository
from storage.seed import seed_network


class TestModelsAndValidation(unittest.TestCase):
    def test_hub_validation_rejects_invalid_inputs(self) -> None:
        base = dict(
            id="hub_1",
            name="Test Hub",
            city="Test City",
            country="Testland",
            hub_type="airport",
            latitude=32.0,
            longitude=34.8,
            min_transfer_buffer_mins=60,
            iata_code="TLV",
        )
        hub = Hub.from_dict(base)
        self.assertEqual(hub.iata_code, "TLV")

        with self.assertRaises(ValueError):
            Hub.from_dict({**base, "latitude": 91.0})
        with self.assertRaises(ValueError):
            Hub.from_dict({**base, "longitude": -181.0})
        with self.assertRaises(ValueError):
            Hub.from_dict({**base, "hub_type": "spaceport"})
        with self.assertRaises(ValueError):
            Hub.from_dict({**base, "iata_code": "TOOLONG"})
        with self.assertRaises(ValueError):
            Hub.from_dict({**base, "min_transfer_buffer_mins": True})

    def test_leg_validation_rejects_self_loop_and_bad_fields(self) -> None:
        base = dict(
            id="leg_1",
            origin_hub_id="hub_a",
            destination_hub_id="hub_b",
            mode="train",
            carrier_or_line="Express 1",
            departure_time_utc="09:45",
            duration_mins=30,
            distance_km=25.0,
            cost_usd=10.0,
        )
        leg = TransportLeg.from_dict(base)
        self.assertTrue(leg.is_active)

        with self.assertRaises(ValueError):
            TransportLeg.from_dict({**base, "destination_hub_id": "hub_a"})
        with self.assertRaises(ValueError):
            TransportLeg.from_dict({**base, "departure_time_utc": "25:00"})
        with self.assertRaises(ValueError):
            TransportLeg.from_dict({**base, "duration_mins": 0})
        with self.assertRaises(ValueError):
            TransportLeg.from_dict({**base, "cost_usd": -1.0})


class TestTransitRepository(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "network.json"
        self.repo = TransitRepository(self.db_path)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_add_hub_auto_walk_transfer_and_backup(self) -> None:
        h1 = self.repo.add_hub(
            {
                "id": "hub_a",
                "name": "Station A",
                "city": "Tel Aviv",
                "country": "Israel",
                "hub_type": "bus_stop",
                "latitude": 32.0558,
                "longitude": 34.7794,
                "min_transfer_buffer_mins": 10,
            }
        )
        h2 = self.repo.add_hub(
            {
                "id": "hub_b",
                "name": "Station B",
                "city": "Tel Aviv",
                "country": "Israel",
                "hub_type": "train_station",
                "latitude": 32.0542,
                "longitude": 34.7848,
                "min_transfer_buffer_mins": 10,
            }
        )

        # ~0.54 km apart -> bidirectional walk_transfer legs created
        out_a = self.repo.get_outgoing_legs(h1.id)
        out_b = self.repo.get_outgoing_legs(h2.id)
        self.assertEqual(len(out_a), 1)
        self.assertEqual(len(out_b), 1)
        self.assertEqual(out_a[0].mode, "walk_transfer")
        self.assertEqual(out_a[0].destination_hub_id, h2.id)
        self.assertEqual(out_b[0].destination_hub_id, h1.id)
        self.assertGreater(out_a[0].duration_mins, 0)

        # Backup snapshot exists after second write
        self.assertTrue(self.repo.store.backup_path.exists())

        # Reload from disk verifies persistence
        reloaded = TransitRepository(self.db_path)
        self.assertEqual(len(reloaded.list_hubs()), 2)
        self.assertEqual(len(reloaded.list_legs()), 2)

    def test_foreign_key_integrity_and_auto_distance(self) -> None:
        self.repo.add_hub(
            {
                "id": "hub_tlv",
                "name": "TLV",
                "city": "Tel Aviv",
                "country": "Israel",
                "hub_type": "airport",
                "iata_code": "TLV",
                "latitude": 32.0055,
                "longitude": 34.8854,
                "min_transfer_buffer_mins": 120,
            }
        )
        self.repo.add_hub(
            {
                "id": "hub_lhr",
                "name": "LHR",
                "city": "London",
                "country": "UK",
                "hub_type": "airport",
                "iata_code": "LHR",
                "latitude": 51.4700,
                "longitude": -0.4543,
                "min_transfer_buffer_mins": 120,
            }
        )

        with self.assertRaises(ValueError):
            self.repo.add_transport_leg(
                {
                    "origin_hub_id": "hub_tlv",
                    "destination_hub_id": "hub_missing",
                    "mode": "flight",
                    "carrier_or_line": "Test",
                    "duration_mins": 300,
                    "cost_usd": 200.0,
                }
            )

        leg = self.repo.add_transport_leg(
            {
                "id": "leg_tlv_lhr",
                "origin_hub_id": "hub_tlv",
                "destination_hub_id": "hub_lhr",
                "mode": "flight",
                "carrier_or_line": "El Al LY315",
                "departure_time_utc": "09:15",
                "duration_mins": 325,
                "cost_usd": 340.0,
            }
        )
        expected_km = round(haversine_km(32.0055, 34.8854, 51.4700, -0.4543), 3)
        self.assertAlmostEqual(leg.distance_km, expected_km, places=2)

    def test_delete_hub_cascade_and_block(self) -> None:
        self.repo.add_hub(
            {
                "id": "h1",
                "name": "H1",
                "city": "C1",
                "country": "X",
                "hub_type": "bus_stop",
                "latitude": 0.0,
                "longitude": 0.0,
                "min_transfer_buffer_mins": 5,
            }
        )
        self.repo.add_hub(
            {
                "id": "h2",
                "name": "H2",
                "city": "C2",
                "country": "X",
                "hub_type": "bus_stop",
                "latitude": 1.0,
                "longitude": 1.0,
                "min_transfer_buffer_mins": 5,
            }
        )
        self.repo.add_transport_leg(
            {
                "id": "l1",
                "origin_hub_id": "h1",
                "destination_hub_id": "h2",
                "mode": "bus",
                "carrier_or_line": "B1",
                "duration_mins": 60,
                "cost_usd": 5.0,
            }
        )

        with self.assertRaises(ValueError):
            self.repo.delete_hub("h1", cascade=False)

        removed = self.repo.delete_hub("h1", cascade=True)
        self.assertEqual([leg.id for leg in removed], ["l1"])
        self.assertIsNone(self.repo.get_hub("h1"))
        self.assertEqual(len(self.repo.list_legs()), 0)

    def test_spatial_query_and_active_snapshot(self) -> None:
        self.repo.add_hub(
            {
                "id": "ant_west",
                "name": "West",
                "city": "Fiji",
                "country": "FJ",
                "hub_type": "bus_stop",
                "latitude": -17.7,
                "longitude": 179.9,
                "min_transfer_buffer_mins": 5,
            },
            auto_walk_transfers=False,
        )
        self.repo.add_hub(
            {
                "id": "ant_east",
                "name": "East",
                "city": "Fiji",
                "country": "FJ",
                "hub_type": "bus_stop",
                "latitude": -17.7,
                "longitude": -179.9,
                "min_transfer_buffer_mins": 5,
            },
            auto_walk_transfers=False,
        )
        nearby = self.repo.find_nearby_hubs(-17.7, 179.95, 50.0)
        self.assertEqual([hub.id for hub, _ in nearby], ["ant_west", "ant_east"])

        self.repo.add_transport_leg(
            {
                "id": "inactive_leg",
                "origin_hub_id": "ant_west",
                "destination_hub_id": "ant_east",
                "mode": "bus",
                "carrier_or_line": "Inactive",
                "duration_mins": 30,
                "cost_usd": 2.0,
                "is_active": False,
            }
        )
        hubs, active_legs = self.repo.load_active_graph_snapshot()
        self.assertEqual(len(hubs), 2)
        self.assertEqual(len(active_legs), 0)

    def test_concurrent_writes_are_thread_safe(self) -> None:
        errors: list[Exception] = []

        def worker(idx: int) -> None:
            try:
                self.repo.add_hub(
                    {
                        "id": f"hub_{idx}",
                        "name": f"Hub {idx}",
                        "city": "City",
                        "country": "Country",
                        "hub_type": "bus_stop",
                        "latitude": 10.0 + idx * 0.5,
                        "longitude": 20.0 + idx * 0.5,
                        "min_transfer_buffer_mins": 5,
                    },
                    auto_walk_transfers=False,
                )
            except Exception as exc:  # pragma: no cover
                errors.append(exc)

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(12)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(errors, [])
        self.assertEqual(len(self.repo.list_hubs()), 12)
        with self.db_path.open("r", encoding="utf-8") as fh:
            parsed = json.load(fh)
        self.assertEqual(len(parsed["hubs"]), 12)


class TestSeedIdempotency(unittest.TestCase):
    def test_seed_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "seed.json"
            repo1 = seed_network(db_path)
            self.assertEqual(len(repo1.list_hubs()), 13)
            self.assertEqual(len(repo1.list_legs()), 31)

            # Mutate, then call seed_network without reset -> preserved
            repo1.add_hub(
                {
                    "id": "custom_hub",
                    "name": "Custom",
                    "city": "X",
                    "country": "Y",
                    "hub_type": "bus_stop",
                    "latitude": 0.0,
                    "longitude": 0.0,
                    "min_transfer_buffer_mins": 5,
                }
            )
            repo2 = seed_network(db_path, reset=False)
            self.assertEqual(len(repo2.list_hubs()), 14)

            # Reset restores original 13 hubs
            repo3 = seed_network(db_path, reset=True)
            self.assertEqual(len(repo3.list_hubs()), 13)


if __name__ == "__main__":
    unittest.main()
