"""Black-box HTTP + PostgreSQL integration tests. Use a disposable database."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
from threading import Barrier, Thread
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

import psycopg

from server import create_server


class BookingIntegrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dsn = os.environ["DATABASE_URL"]
        schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
        with psycopg.connect(cls.dsn) as conn:
            conn.execute(schema)
        cls.server = create_server(cls.dsn, port=0)
        cls.url = f"http://127.0.0.1:{cls.server.server_port}/bookings"
        cls.server_thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.server_thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server_thread.join(timeout=10)
        cls.server.server_close()

    def setUp(self):
        self.resource = "synthetic-" + uuid4().hex[:16]
        self.addCleanup(self.delete_test_rows)

    def delete_test_rows(self):
        with psycopg.connect(self.dsn) as conn:
            conn.execute("DELETE FROM bookings WHERE resource_id = %s", (self.resource,))

    def post(self, start, gate=None):
        request = Request(
            self.url,
            method="POST",
            headers={"Content-Type": "application/json"},
            data=json.dumps({"resource_id": self.resource, "starts_at": start}).encode(),
        )
        if gate is not None:
            gate.wait(timeout=5)
        try:
            with urlopen(request, timeout=10) as response:
                return response.status, json.loads(response.read())
        except HTTPError as error:
            with error:
                return error.code, json.loads(error.read())

    def test_same_slot_concurrently_returns_one_created_and_one_conflict(self):
        gate = Barrier(2)
        with ThreadPoolExecutor(max_workers=2) as clients:
            # Different timezone offsets, same instant and same bookable resource.
            first = clients.submit(self.post, "2032-06-01T15:00:00Z", gate)
            second = clients.submit(self.post, "2032-06-01T12:00:00-03:00", gate)
            responses = dict([first.result(timeout=15), second.result(timeout=15)])

        self.assertEqual(set(responses), {201, 409})
        self.assertEqual(responses[409], {"error": "slot_already_booked"})
        with psycopg.connect(self.dsn) as conn:
            rows = conn.execute(
                "SELECT id FROM bookings WHERE resource_id = %s",
                (self.resource,),
            ).fetchall()
        self.assertEqual(rows, [(responses[201]["id"],)])

    def test_adjacent_slots_are_independent(self):
        self.assertEqual(self.post("2032-06-01T15:00:00Z")[0], 201)
        self.assertEqual(self.post("2032-06-01T15:30:00Z")[0], 201)

    def test_requires_timezone_and_slot_boundary(self):
        self.assertEqual(self.post("2032-06-01T15:00:00")[0], 400)
        self.assertEqual(self.post("2032-06-01T15:15:00Z")[0], 400)


if __name__ == "__main__":
    unittest.main()
