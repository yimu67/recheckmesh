"""Integration tests using only temporary loopback ports."""

import json
import socket
import unittest
from http.client import HTTPConnection
from unittest.mock import patch

from network import HOST, PATH, pull, running_catalog
from replay import Replica, load_trace

TRACE = load_trace()
SKU = ("import", "v1", "sku")
COUNT = ("import", "v1", "quantity")
FIX = ("import", "v2", "sku")


def request(server, path, method="GET"):
    connection = HTTPConnection(HOST, server.server_port, timeout=2)
    try:
        connection.request(method, path)
        response = connection.getresponse()
        return response.status, response.read()
    finally:
        connection.close()


class NetworkTests(unittest.TestCase):
    def test_ambiguous_snapshot_invalidates_cached_approval(self):
        for payload in (b'{"stream":"catalog","head":6,"head":5,"events":[]}',
                        b'{"stream":"catalog","head":6,"events":[{"action":"stop","action":"approve"}]}'):
            node = Replica()
            node.sync(TRACE[:5], 5)
            with patch("network.HTTPConnection") as connection:
                response = connection.return_value.getresponse.return_value
                response.status = 200
                response.read.return_value = payload
                with self.assertRaisesRegex(ValueError, "duplicate JSON member"):
                    pull(node, 1)
            self.assertEqual(node.query(*SKU)["reason"], "stale")
            self.assertEqual(node.head, 5)

    def test_read_only_suffix(self):
        with running_catalog(TRACE) as server:
            self.assertEqual(server.server_address[0], "127.0.0.1")
            server.advance(8)
            for after in (0, 5, 8):
                code, body = request(server, f"{PATH}?after={after}")
                self.assertEqual(code, 200)
                self.assertEqual(json.loads(body), {
                    "stream": "catalog", "head": 8, "events": TRACE[after:8],
                })
            for query in ("", "?after=-1", "?after=2&after=3", "?after=x"):
                self.assertEqual(request(server, PATH + query)[0], 400)
            self.assertEqual(request(server, PATH + "?after=9")[0], 409)
            self.assertEqual(request(server, "/unknown?after=0")[0], 404)
            self.assertGreaterEqual(request(server, PATH, "POST")[0], 400)
            self.assertEqual(server.head, 8)
        self.assertEqual(server.socket.fileno(), -1)

    def test_two_replicas_catch_up(self):
        a, b = Replica(), Replica()
        with running_catalog(TRACE) as server:
            port = server.server_port
            server.advance(5)
            for node in (a, b):
                pull(node, port)
                self.assertEqual(node.query(*SKU)["status"], "ALLOW")
            b.disconnect()
            server.advance(7)
            pull(a, port)
            self.assertEqual(a.query(*SKU)["reason"], "counterexample")
            self.assertEqual(b.query(*SKU)["status"], "HOLD")
            self.assertEqual(b.cursor, 5)
            for head, key, status in ((8, SKU, "BLOCK"), (8, SKU, "BLOCK"),
                                      (10, FIX, "ALLOW"), (11, FIX, "BLOCK")):
                server.advance(head)
                pull(a, port)
                pull(b, port)
                self.assertEqual(b.cursor, head)
                self.assertEqual(a.query(*key), b.query(*key))
                self.assertEqual(b.query(*key)["status"], status)
                self.assertEqual(b.query(*COUNT)["status"], "ALLOW")
                self.assertEqual(b.query(*SKU)["status"], "BLOCK")

    def test_gap_and_older_server_disable_cached_approval(self):
        node = Replica()
        node.sync(TRACE[:5], 5)
        broken = TRACE.copy()
        broken[5] = TRACE[6]
        with running_catalog(broken) as server:
            server.advance(8)
            with self.assertRaisesRegex(ValueError, "noncontiguous"):
                pull(node, server.server_port)
            self.assertEqual(node.query(*SKU)["status"], "HOLD")
        with running_catalog(TRACE) as server:
            server.advance(4)
            node.sync([], 5)
            with self.assertRaisesRegex(ValueError, "409"):
                pull(node, server.server_port)
            self.assertEqual(node.query(*SKU)["status"], "HOLD")

    def test_timeout_disables_cached_approval(self):
        node = Replica()
        node.sync(TRACE[:5], 5)
        self.assertEqual(node.query(*SKU)["status"], "ALLOW")
        # A listening socket completes the handshake but never sends a reply.
        with socket.socket() as silent:
            silent.bind((HOST, 0))
            silent.listen()
            with self.assertRaises(TimeoutError):
                pull(node, silent.getsockname()[1], timeout=0.1)
        self.assertEqual(node.query(*SKU)["status"], "HOLD")
        self.assertEqual(node.cursor, 5)


if __name__ == "__main__":
    unittest.main()
