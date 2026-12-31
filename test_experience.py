"""Public vectors, evidence provenance and revision boundaries for 0.2."""

import unittest
from pathlib import Path

from experience import Replica, load_trace
from replay import decode

TRACE = load_trace()
SKU = ("import", "v1", "sku", "legacy")
V2 = ("import", "v2", "sku", "legacy")


def through(head):
    node = Replica()
    node.sync(TRACE[:head], head)
    return node


class ExperienceTests(unittest.TestCase):
    def test_decision_vectors(self):
        path = Path(__file__).with_name("experience_vectors.json")
        for row in decode(path.read_text(encoding="ascii")):
            with self.subTest(row=row):
                head, online, revision, scope, env, status, reason, basis = row
                node = through(head)
                if not online:
                    node.disconnect()
                self.assertEqual(node.query("import", revision, scope, env), {
                    "stream": "experience-02", "cursor": head, "method": "import",
                    "revision": revision, "scope": scope, "environment": env,
                    "status": status, "reason": reason, "basis": basis,
                })

    def test_evidence_counts_and_origin(self):
        for head, outcome, count, first, missing, groups in (
            (20, "unknown", 0, [], 0, []),
            (21, "unknown", 0, [], 1, []),
            (22, "fail", 1, ["e22"], 0, ["A"]),
            (23, "fail", 2, ["e22"], 0, ["A"]),
            (25, "fail", 3, ["e22", "e25"], 0, ["A"]),
            (26, "fail", 3, ["e22", "e25"], 1, ["A"]),
            (27, "fail", 4, ["e22", "e25", "e27"], 0, ["A", "B"]),
        ):
            with self.subTest(head=head):
                node = through(head)
                node.sync(TRACE[:head], head)
                self.assertEqual(node.evidence(*SKU, "00123"), {
                    "input": "00123", "outcome": outcome, "report_count": count,
                    "first_reports": first, "unreported": missing, "operators": groups,
                })
        node = through(34)
        self.assertEqual(node.evidence(*SKU, "00123")["outcome"], "fail")
        self.assertEqual(node.evidence(*V2, "00123")["outcome"], "pass")
        self.assertEqual(node.evidence(*SKU[:3], "clean", "00123")["outcome"], "unknown")

    def test_ten_thousand_reports_cannot_approve(self):
        node = through(5)
        copies = [dict(TRACE[4], id=f"copy{i}", seq=i, actor="lab-b")
                  for i in range(6, 10005)]
        node.sync(copies, 10004)
        obs = node.evidence(*SKU, "12345")
        self.assertEqual(obs["report_count"], 10000)
        self.assertEqual(obs["first_reports"], ["e5"])
        self.assertEqual(obs["operators"], ["A"])
        self.assertEqual(node.query(*SKU)["reason"], "pending")
        with self.assertRaises(ValueError):
            node.sync([dict(TRACE[7], seq=10005)], 10005)

    def test_volume_cannot_overrule_a_new_counterexample(self):
        node = through(20)
        copies = [dict(TRACE[4], id=f"relay{i}", seq=i, actor="lab-b")
                  for i in range(21, 10021)]
        node.sync(copies, 10020)
        node.sync([dict(e, seq=e["seq"] + 10000) for e in TRACE[20:22]], 10022)
        self.assertEqual(node.query(*SKU)["reason"], "counterexample")
        node.sync([dict(e, seq=e["seq"] + 10000) for e in TRACE[22:28]], 10028)
        self.assertEqual(node.query(*SKU)["reason"], "stopped")
        self.assertEqual(node.query(*SKU[:3], "clean")["status"], "ALLOW")

    def test_late_parent_evidence_before_review_adds_regression(self):
        # A run begun before the stop arrives in time for the v2 review.
        trial = dict(TRACE[23], id="extra", input="00099", seq=28)
        report = dict(TRACE[24], id="late", trial="extra", expected="00099",
                      actual="99", seq=35)
        node = through(27)
        node.sync([trial] + [dict(e, seq=e["seq"] + 1) for e in TRACE[27:33]]
                  + [report], 35)
        approval = dict(TRACE[33], seq=36)
        with self.assertRaises(ValueError):
            node.sync([approval], 36)
        approval["samples"] = approval["samples"] + ["00099"]
        node.sync([approval], 36)
        self.assertEqual(node.query(*V2)["status"], "ALLOW")
        self.assertEqual(node.query(*SKU)["status"], "BLOCK")

    def test_closed_schema_and_authority(self):
        for seq, change in (
            (1, {"stream": "catalog"}), (2, {"kind": "other"}),
            (3, {"environment": "other"}), (4, {"actor": "lab-c"}),
            (5, {"operator": "B"}), (8, {"actor": "author"}),
            (9, {"environment": "legacy"}), (15, {"knowledge": "e1"}),
            (28, {"actor": "lab-a"}), (29, {"parent": "e9"}),
            (29, {"fix": "e25"}), (29, {"environment": "clean"}),
            (35, {"actor": "reviewer"}),
        ):
            with self.subTest(seq=seq, change=change):
                node = through(seq - 1)
                with self.assertRaises(ValueError):
                    node.sync([dict(TRACE[seq - 1], **change)], seq)
                self.assertEqual(node.cursor, seq - 1)
                node.sync(TRACE[seq-1:], 35)
                self.assertEqual(node.query(*V2)["basis"], "e35")

    def test_revocation_is_terminal(self):
        for original in (TRACE[3], TRACE[29], TRACE[33], TRACE[34]):
            node = through(35)
            with self.assertRaises(ValueError):
                node.sync([dict(original, seq=36, id="new")], 36)
            self.assertEqual(node.query(*V2)["reason"], "stale")


if __name__ == "__main__":
    unittest.main()
