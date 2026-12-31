"""Standard-library tests for the synthetic RecheckMesh catalog."""

import json
from pathlib import Path
import unittest

from replay import Replica, check, load_trace

TRACE = load_trace()
SKU = ("import", "v1", "sku")
COUNT = ("import", "v1", "quantity")
FIX = ("import", "v2", "sku")


def replay(head):
    node = Replica()
    node.sync(TRACE[:head], head)
    return node


class CatalogTests(unittest.TestCase):
    def test_public_vectors(self):
        rows = json.loads(Path(__file__).with_name("vectors.json").read_text(encoding="ascii"))
        for cursor, online, revision, scope, status, reason in rows:
            with self.subTest(cursor=cursor, online=online, revision=revision, scope=scope):
                node = replay(cursor)
                if not online:
                    node.disconnect()
                self.assertEqual(node.query("import", revision, scope), {
                    "stream": "catalog", "cursor": cursor, "method": "import",
                    "revision": revision, "scope": scope, "status": status, "reason": reason,
                })

    def test_portable_fixture_types(self):
        self.assertEqual(check(SKU, "000"), ("000", "0"))
        self.assertEqual(check(SKU, "00X"), ("00X", "00X"))
        for key, value in [(COUNT, "1_0"), (COUNT, "1"*16), (SKU, ""), (SKU, "A"*65)]:
            with self.assertRaises(ValueError):
                check(key, value)
        node = replay(5)
        node.sync([dict(TRACE[5], scope="quantity", input="01")], 6)
        with self.assertRaises(ValueError):
            node.sync([dict(TRACE[6], expected=True, actual=1)], 7)
        self.assertEqual(node.query(*COUNT)["reason"], "stale")

    def test_exact_lookup(self):
        node = replay(4)
        self.assertEqual(node.query(*SKU), {
            "stream": "catalog", "cursor": 4, "method": "import", "revision": "v1",
            "scope": "sku", "status": "ALLOW", "reason": "approved",
        })
        self.assertEqual(node.query(*COUNT)["reason"], "pending")
        for key in (FIX, ("import", "v3", "sku"), ("other", "v1", "sku")):
            self.assertEqual(node.query(*key)["status"], "HOLD")

    def test_scoped_stop_and_fix(self):
        self.assertEqual(check(SKU, "00123"), ("00123", "123"))
        self.assertEqual(check(COUNT, "07"), (7, 7))
        self.assertEqual(check(FIX, "00123"), ("00123", "00123"))
        for head, key, status, reason in (
            (6, SKU, "ALLOW", "approved"), (7, SKU, "HOLD", "counterexample"),
            (8, SKU, "BLOCK", "stopped"), (9, FIX, "HOLD", "pending"),
            (10, FIX, "ALLOW", "approved"), (10, SKU, "BLOCK", "stopped"),
            (11, FIX, "BLOCK", "revoked"), (11, SKU, "BLOCK", "revoked"),
        ):
            with self.subTest(head=head, key=key):
                node = replay(head)
                result = node.query(*key)
                self.assertEqual((result["status"], result["reason"]), (status, reason))
                self.assertEqual(node.query(*COUNT)["status"], "ALLOW")
                self.assertEqual(node.query("import", "v2", "quantity")["reason"], "unknown")

    def test_disconnect_and_partial_reconnect(self):
        node = replay(5)
        node.disconnect()
        self.assertEqual(node.query(*SKU)["status"], "HOLD")
        node.sync(TRACE[node.cursor:6], 10)
        self.assertEqual(node.query(*SKU)["reason"], "stale")
        with self.assertRaises(ValueError):
            node.sync([], 6)
        node.sync(TRACE[node.cursor:10], 10)
        for key in (SKU, FIX, COUNT):
            self.assertEqual(node.query(*key), replay(10).query(*key))

    def test_redelivery_is_idempotent(self):
        node = replay(10)
        node.sync(TRACE, 11)
        node.sync(TRACE, 11)
        self.assertEqual(node.cursor, 11)
        self.assertEqual(node.query(*FIX), replay(11).query(*FIX))

    def test_refuse_bad_history(self):
        for events, head in (
            ([], 4), ([TRACE[6]], 7), ([dict(TRACE[4], id="new")], 5),
            ([dict(TRACE[4], samples=["00"])], 5), ([dict(TRACE[5], stream="other")], 6),
            ([TRACE[5]], 5),
        ):
            with self.subTest(events=events, head=head):
                node = replay(5)
                with self.assertRaises(ValueError):
                    node.sync(events, head)
                self.assertEqual(node.cursor, 5)
                self.assertEqual(node.query(*SKU)["reason"], "stale")

    def test_invalid_actions(self):
        for seq, changes in (
            (3, {"requires": {"sku": "e2", "quantity": "e1"}}),
            (4, {"samples": ["12345", "A102", "00123"]}),
            (6, {"actor": "author"}), (7, {"actual": "00123"}),
            (8, {"scope": "quantity"}), (9, {"fix": "e6"}),
            (10, {"actor": "author"}), (10, {"samples": ["12345", "A102", "00007"]}),
            (10, {"samples": ["12345", "A102", "00123"]}), (11, {"actor": "reviewer"}),
        ):
            with self.subTest(seq=seq, changes=changes):
                node = replay(seq - 1)
                with self.assertRaises(ValueError):
                    node.sync([dict(TRACE[seq - 1], **changes)], seq)
                self.assertEqual(node.cursor, seq - 1)

    def test_blocked_use_cannot_be_logged(self):
        for head, rev in ((8, "v1"), (9, "v2"), (11, "v2")):
            node = replay(head)
            use = dict(TRACE[5], id="new", seq=head + 1, revision=rev)
            with self.assertRaises(ValueError):
                node.sync([use], head + 1)


if __name__ == "__main__":
    unittest.main()
