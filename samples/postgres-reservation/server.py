"""Minimal fixed-slot appointment API, using synthetic data only."""

from __future__ import annotations

import argparse
import json
import os
import re
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg


class BookingHandler(BaseHTTPRequestHandler):
    def reply(self, code: HTTPStatus, value: dict) -> None:
        data = json.dumps(value).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        if self.path == "/health":
            self.reply(HTTPStatus.OK, {"status": "ok"})
        else:
            self.reply(HTTPStatus.NOT_FOUND, {"error": "not_found"})

    def do_POST(self) -> None:
        if self.path != "/bookings":
            self.reply(HTTPStatus.NOT_FOUND, {"error": "not_found"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 4096:
                raise ValueError("invalid request size")
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError("invalid request body")
            resource = body["resource_id"]
            if not isinstance(resource, str) or re.fullmatch(r"[a-z][a-z0-9-]{0,39}", resource) is None:
                raise ValueError("invalid resource")
            start = datetime.fromisoformat(body["starts_at"])
            if start.utcoffset() is None:
                raise ValueError("timezone is required")
            start = start.astimezone(timezone.utc)
            if start.minute not in (0, 30) or start.second or start.microsecond:
                raise ValueError("slots must begin at a half-hour boundary")
        except (KeyError, TypeError, ValueError, OverflowError):
            self.reply(
                HTTPStatus.BAD_REQUEST,
                {"error": "expected resource_id and timezone-aware starts_at on a half-hour boundary"},
            )
            return

        try:
            # Independent connection per request. Reply only after commit.
            with psycopg.connect(self.server.database_url, connect_timeout=5) as conn:
                row = conn.execute(
                    """
                    INSERT INTO bookings (resource_id, starts_at)
                    VALUES (%s, %s)
                    ON CONFLICT (resource_id, starts_at) DO NOTHING
                    RETURNING id
                    """,
                    (resource, start),
                ).fetchone()
        except psycopg.Error:
            self.log_error("database operation failed")
            self.reply(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "database_unavailable"})
            return

        if row is None:
            self.reply(HTTPStatus.CONFLICT, {"error": "slot_already_booked"})
        else:
            self.reply(
                HTTPStatus.CREATED,
                {"id": row[0], "resource_id": resource, "starts_at": start.isoformat()},
            )


def create_server(database_url: str, host: str = "127.0.0.1", port: int = 8000):
    server = ThreadingHTTPServer((host, port), BookingHandler)
    server.database_url = database_url
    return server


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8000, type=int)
    args = parser.parse_args()
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        parser.error("set DATABASE_URL first")
    with create_server(database_url, args.host, args.port) as server:
        print(f"Listening on http://{args.host}:{args.port}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
