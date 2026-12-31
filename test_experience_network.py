"""v0.2 integration tests over actual loopback HTTP."""

import json
import unittest
from http.client import HTTPConnection

import network
from experience import Replica, load_trace
from experience_network import pull, running_experience

TRACE = load_trace()
SKU = ("import", "v1", "sku", "legacy")
CLEAN = ("import", "v1", "sku", "clean")
COUNT = ("import", "v1", "quantity", "legacy")
FIX = ("import", "v2", "sku", "legacy")


class ExperienceNetworkTests(unittest.TestCase):
    def assert_result(self, node, key, status, reason):
        result = node.query(*key)
        self.assertEqual((result["cursor"], result["status"], result["reason"]),
                         (node.cursor, status, reason))

    def test_offline_client_catches_up_on_scoped_stop(self):
        a, b = Replica(), Replica()
        with running_experience(TRACE) as server:
            port = server.server_port
            server.advance(20)
            for node in (a, b):
                pull(node, port)
                for key in (SKU, CLEAN, COUNT):
                    self.assert_result(node, key, "ALLOW", "approved")
            b.disconnect()
            for head, operators in ((22, ["A"]), (23, ["A"]), (25, ["A"]), (27, ["A", "B"])):
                server.advance(head)
                pull(a, port)
                self.assertEqual(a.cursor, head)
                self.assert_result(a, SKU, "HOLD", "counterexample")
                self.assertEqual(a.evidence(*SKU, "00123")["operators"], operators)
                self.assert_result(b, SKU, "HOLD", "stale")
                self.assertEqual(b.cursor, 20)

            # B's first refresh must apply the stop before it considers a queued use.
            allowed = ("ALLOW", "approved")
            stopped = ("BLOCK", "stopped")
            revoked = ("BLOCK", "revoked")
            for head, legacy, clean, replacement in (
                (28, stopped, allowed, ("HOLD", "unknown")),
                (29, stopped, allowed, ("HOLD", "pending")),
                (34, stopped, allowed, allowed),
                (35, revoked, revoked, revoked),
            ):
                server.advance(head)
                pull(a, port)
                pull(b, port)
                self.assertEqual((a.cursor, b.cursor), (head, head))
                self.assertEqual(a.evidence(*SKU, "00123"), b.evidence(*SKU, "00123"))
                for key, expected in ((SKU, legacy), (CLEAN, clean),
                                      (FIX, replacement), (COUNT, allowed)):
                    with self.subTest(head=head, key=key):
                        self.assert_result(b, key, *expected)
                        self.assertEqual(a.query(*key), b.query(*key))
            pull(b, port)  # Already at the head: an empty suffix must preserve state.
            self.assertEqual(a.query(*FIX), b.query(*FIX))

    def test_gap_and_wrong_profile_hold_until_recovery(self):
        node = Replica()
        broken = TRACE.copy()
        broken[21] = TRACE[22]
        with running_experience(TRACE) as good:
            good.advance(20)
            pull(node, good.server_port)
            self.assert_result(node, SKU, "ALLOW", "approved")
            with running_experience(broken) as bad:
                bad.advance(28)
                with self.assertRaisesRegex(ValueError, "noncontiguous"):
                    pull(node, bad.server_port)
            self.assertEqual(node.cursor, 20)
            self.assert_result(node, SKU, "HOLD", "stale")
            pull(node, good.server_port)
            self.assert_result(node, SKU, "ALLOW", "approved")
            with network.running_catalog([]) as old_profile:
                with self.assertRaisesRegex(ValueError, "404"):
                    pull(node, old_profile.server_port)
            self.assert_result(node, SKU, "HOLD", "stale")
            good.advance(28)
            pull(node, good.server_port)
            self.assert_result(node, SKU, "BLOCK", "stopped")

    def test_read_only_endpoint(self):
        with running_experience(TRACE) as server:
            server.advance(len(TRACE))
            self.assertEqual(server.server_address[0], "127.0.0.1")
            path = "/v0/streams/experience-02/events?after=1"
            for method, url, code in (
                ("GET", path, 200),
                ("POST", path, 501),
                ("GET", "/v0/streams/catalog/events?after=1", 404),
            ):
                with self.subTest(method=method, path=url):
                    connection = HTTPConnection("127.0.0.1", server.server_port, timeout=2)
                    try:
                        connection.request(method, url)
                        response = connection.getresponse()
                        self.assertEqual(response.status, code)
                        if code == 200:
                            self.assertEqual(json.loads(response.read()), {
                                "stream": "experience-02", "head": len(TRACE),
                                "events": TRACE[1:],
                            })
                    finally:
                        connection.close()


if __name__ == "__main__":
    unittest.main()
