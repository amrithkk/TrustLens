"""Dataset contracts and registration regression tests."""
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from backend.datasets import prepare, DatasetRegistry
from backend.assessment import config
from backend.contracts import validate_config

HEADER = "transaction_id,timestamp,sender_id,receiver_id,amount,currency,status,description\n"
ROW = "x,2026-11-20T09:00:00+05:30,C001,B009,100,INR,INITIATED,deposit\n"
ENTITIES = "entity_id,name\nC001,Rahul\nB009,Example\n"
SANCTIONS = "sanction_id,entity_id,entity_name\nSL1,B009,Example\n"


class TestDatasets(unittest.TestCase):
    def test_registration_and_quarantine(self):
        data = prepare(HEADER + ROW + ROW, ENTITIES, SANCTIONS)
        self.assertEqual(len(data["transactions"]), 1)
        self.assertEqual(data["quarantine"][0]["row"], 3)
        self.assertNotEqual(data["sanctions"][0]["entity_id"], "B009")
        with TemporaryDirectory() as directory:
            registry = DatasetRegistry(Path(directory) / "test.db")
            self.assertEqual(registry.register(data), registry.register(data))
            self.assertEqual(registry.get(data["id"]), data)
            self.assertEqual(registry.advance(data["id"], 0), 1)
            self.assertEqual(registry.advance(data["id"], 0), 1)

    def test_bad_schema(self):
        with self.assertRaises(ValueError):
            prepare("foo\nbar\n", ENTITIES, SANCTIONS)

    def test_config(self):
        cfg = config()
        cfg["max_questions"] = 20
        with self.assertRaises(ValueError):
            validate_config(cfg)
