"""Adversarial tests for the public v0.2 replay interface."""

import unittest

from experience import Replica, load_trace

TRACE = load_trace()
SKU = ("import", "v1", "sku", "legacy")


def event(seq, **changes):
    """Vary a single fixture event, leaving the published trace intact."""
    return {**TRACE[seq - 1], **changes}


def replay(events):
    node = Replica()
    node.sync(events, len(events))
    return node


class ExperienceBoundaryTests(unittest.TestCase):
    def assert_rejected(self, node, event):
        cursor = node.cursor
        with self.assertRaises(ValueError):
            node.sync([event], cursor + 1)
        self.assertEqual(node.cursor, cursor)
        result = node.query(*SKU)
        self.assertEqual((result["status"], result["reason"]), ("HOLD", "stale"))

    def test_stop_must_cite_an_independent_pair(self):
        # A valid pair exists at this head, but the decision must cite it.
        for reports in (["e22", "e22"],       # identical reference
                        ["e22", "e23"],       # another lab relayed the same trial
                        ["e22", "e25"],       # two operators in group A
                        ["e23", "e25"],       # relaying does not change group A
                        ["e22", "e7"]):       # an unrelated passing test
            with self.subTest(reports=reports):
                node = replay(TRACE[:27])
                self.assert_rejected(node, event(28, reports=reports))
                node.sync([event(28)], 28)
                self.assertEqual(node.query(*SKU)["status"], "BLOCK")

    def test_equal_outputs_do_not_merge_distinct_failures(self):
        # "00123" and "000123" both lose their zeros and yield "123".
        node = replay(TRACE[:25] + [event(26, input="000123"),
                                    event(27, expected="000123", actual="123")])
        self.assertEqual(node.query(*SKU)["reason"], "counterexample")
        self.assert_rejected(node, event(28))

    def test_evidence_cannot_move_between_environments(self):
        clean = TRACE[:25] + [event(26, target="e9")]
        self.assert_rejected(replay(clean), event(27))  # legacy result is wrong here
        node = replay(clean + [event(27, actual="00123")])
        self.assertEqual(node.query("import", "v1", "sku", "clean")["status"], "ALLOW")
        self.assert_rejected(node, event(28))

    def test_approval_needs_two_independent_successes_on_required_input(self):
        same_group = TRACE[:5] + [event(6, actor="lab-a2"), event(7, actor="lab-a2")]
        self.assert_rejected(replay(same_group), event(8))
        other_input = TRACE[:31] + [event(32, input="00007"),
                                    event(33, expected="00007", actual="00007")]
        self.assert_rejected(replay(other_input), event(34))

    def test_fix_requires_the_entire_regression_set(self):
        required = ["12345", "A102", "00123", "00007"]
        for missing in required:
            with self.subTest(missing=missing):
                samples = [s for s in required if s != missing]
                samples.append(samples[0])  # right length, incomplete coverage
                self.assert_rejected(replay(TRACE[:33]), event(34, samples=samples))

    def test_invalid_trials_and_reports_stay_out_of_history(self):
        for seq, changes in (
            (4, {"mode": "use"}), (4, {"mode": "unknown"}),
            (4, {"target": "missing"}), (4, {"input": True}),
            (22, {"actor": "lab-b"}), (22, {"trial": "missing"}),
            (22, {"actual": "00123"}), (23, {"expected": "123"}),
            (24, {"mode": "use"}), (30, {"mode": "use"}),
        ):
            with self.subTest(seq=seq, changes=changes):
                node = replay(TRACE[:seq - 1])
                self.assert_rejected(node, event(seq, **changes))
                node.sync([event(seq)], seq)
                self.assertNotEqual(node.query(*SKU)["reason"], "stale")

    def test_quantity_outcomes_require_integers_even_for_zero_and_one(self):
        for value in (0, 1):
            for field in ("expected", "actual"):
                with self.subTest(value=value, field=field):
                    node = replay(TRACE[:15] + [event(16, input=str(value))])
                    report = event(17, expected=value, actual=value)
                    self.assert_rejected(node, {**report, field: bool(value)})
                    node.sync([report], 17)
                    self.assertEqual(node.cursor, 17)


if __name__ == "__main__":
    unittest.main()
