"""Replay the synthetic RecheckMesh 0.2 experience profile with Python 3.10+.

Actor names and their operator groups are fixture inputs. No external code runs.
"""

import argparse
import json
from dataclasses import dataclass, field
from pathlib import Path

from replay import BASE, RULES, STATUS, EventLog, check, decode, require

STREAM = "experience-02"
OPERATORS = {"lab-a": "A", "lab-a2": "A", "lab-b": "B"}
ROLES = {"knowledge": "source", "register": "author", "approve": "reviewer",
         "stop": "reviewer", "revoke": "source"}
FIELDS = {
    "knowledge": {"scope", "rule"},
    "register": {"method", "revision", "scope", "environment", "knowledge"},
    "trial": {"target", "mode", "input"},
    "report": {"trial", "expected", "actual"},
    "approve": {"target", "samples"},
    "stop": {"target", "reports"},
    "revoke": {"knowledge"},
}
COMMON = {"id", "seq", "stream", "kind", "actor"}


@dataclass
class Target:
    key: tuple
    knowledge: str
    challenge: str
    basis: str
    reason: str = "pending"
    parent: str | None = None
    stopped_by: tuple = ()


@dataclass
class Trial:
    target: str
    actor: str
    text: str
    first_report: str | None = None
    reports: int = 0


@dataclass
class Observation:
    trials: list = field(default_factory=list)
    operators: set = field(default_factory=set)
    outcome: str = "unknown"


def run(key, text):
    """Apply the built-in importer with either legacy or text-safe parsing."""
    expected, actual = check(key[:3], text)
    if key[2:] == ("sku", "clean"):
        actual = text
    return expected, actual


class Replica(EventLog):
    stream = STREAM

    def __init__(self):
        super().__init__()
        self.rules = {}          # knowledge ID -> scope
        self.revoked = {}        # knowledge ID -> withdrawal event
        self.index = {}          # exact key -> registration ID
        self.targets = {}        # registration ID -> Target
        self.trials = {}         # trial ID -> Trial
        self.reports = {}        # report ID -> trial ID
        self.observations = {}   # (registration ID, input) -> Observation

    def query(self, method, revision, scope, environment):
        key = method, revision, scope, environment
        item = self.targets.get(self.index.get(key))
        if not self.fresh:
            reason, basis = "stale", None
        elif item is None:
            reason, basis = "unknown", None
        elif item.knowledge in self.revoked:
            reason, basis = "revoked", self.revoked[item.knowledge]
        else:
            reason, basis = item.reason, item.basis
        return dict(stream=STREAM, cursor=self.cursor, method=method, revision=revision,
                    scope=scope, environment=environment, status=STATUS.get(reason, "HOLD"),
                    reason=reason, basis=basis)

    def evidence(self, method, revision, scope, environment, text):
        """Historical summary at this cursor. It does not authorize use."""
        ref = self.index.get((method, revision, scope, environment))
        obs = self.observations.get((ref, text), Observation())
        trials = [self.trials[t] for t in obs.trials]
        return dict(input=text, outcome=obs.outcome,
                    report_count=sum(t.reports for t in trials),
                    first_reports=[t.first_report for t in trials if t.first_report],
                    unreported=sum(t.first_report is None for t in trials),
                    operators=sorted(obs.operators))

    def _apply(self, event):
        kind, actor = event["kind"], event["actor"]
        require(kind in FIELDS, "unknown kind")
        fields = COMMON | FIELDS[kind]
        if kind == "register" and event.get("revision") == "v2":
            fields.update(("parent", "fix"))
        require(event.keys() == fields, "invalid field set")
        if kind in ("trial", "report"):
            require(actor in OPERATORS, "unknown lab")
        else:
            require(actor == ROLES[kind], "wrong role")
        # Actions are limited to the closed set in FIELDS.
        if kind == "knowledge":
            require(RULES[event["scope"]] == event["rule"], "wrong rule")
            self.rules[event["id"]] = event["scope"]
        elif kind == "revoke":
            kid = event["knowledge"]
            require(kid in self.rules and kid not in self.revoked, "invalid withdrawal")
            self.revoked[kid] = event["id"]
        elif kind == "register":
            self._register(event)
        elif kind == "report":
            self._report(event)
        else:
            item = self.targets[event["target"]]
            require(item.knowledge not in self.revoked and item.reason != "stopped",
                    "target is blocked")
            if kind == "trial":
                self._trial(event, item)
            elif kind == "approve":
                self._approve(event, item)
            elif kind == "stop":
                self._stop(event, item)

    def _register(self, event):
        key = (event["method"], event["revision"], event["scope"], event["environment"])
        method, rev, scope, env = key
        kid, eid = event["knowledge"], event["id"]
        require(method == "import" and rev in ("v1", "v2") and key not in self.index,
                "invalid method or duplicate registration")
        require(env in ("legacy", "clean") and self.rules[kid] == scope
                and kid not in self.revoked, "invalid environment or rule")
        challenge = "07" if scope == "quantity" else "12345"
        if rev == "v2":
            old = self.targets[event["parent"]]
            require(scope == "sku" and old.key == (method, "v1", scope, env)
                    and kid == old.knowledge and event["fix"] in old.stopped_by,
                    "invalid correction")
            challenge = self.trials[self.reports[event["fix"]]].text
        self.index[key] = eid
        self.targets[eid] = Target(key, kid, challenge, eid, parent=event.get("parent"))

    def _trial(self, event, item):
        mode, text = event["mode"], event["input"]
        require(mode == "test" or (mode == "use" and item.reason == "approved"),
                "use requires approval")
        run(item.key, text)
        ref, eid = event["target"], event["id"]
        self.trials[eid] = Trial(ref, event["actor"], text)
        self.observations.setdefault((ref, text), Observation()).trials.append(eid)

    def _report(self, event):
        trial = self.trials[event["trial"]]
        item = self.targets[trial.target]
        expected, actual = run(item.key, trial.text)
        require(type(event["expected"]) is type(expected)
                and type(event["actual"]) is type(actual)
                and (event["expected"], event["actual"]) == (expected, actual),
                "unreproducible outcome")
        require(trial.first_report or event["actor"] == trial.actor, "wrong origin")
        self.reports[event["id"]] = event["trial"]
        trial.reports += 1
        if trial.first_report:
            return
        trial.first_report = event["id"]
        obs = self.observations[trial.target, trial.text]
        obs.operators.add(OPERATORS[trial.actor])
        obs.outcome = "pass" if expected == actual else "fail"
        if expected != actual and item.reason in ("pending", "approved"):
            item.reason, item.basis = "counterexample", event["id"]

    def _approve(self, event, item):
        require(item.reason == "pending", "not pending")
        obs = self.observations.get((event["target"], item.challenge))
        require(obs and obs.outcome == "pass" and len(obs.operators) >= 2,
                "missing corroboration")
        needed = BASE[item.key[2]].copy()
        if item.parent:
            needed.add("00007")
            # Re-test every reported parent failure known at review, even if
            # only one counterexample was cited in the earlier stop.
            needed.update(text for (ref, text), obs in self.observations.items()
                          if ref == item.parent and obs.outcome == "fail")
        samples = event["samples"]
        require(isinstance(samples, list) and needed.issubset(samples), "missing regression")
        for text in samples:
            expected, actual = run(item.key, text)
            require(expected == actual, "failed regression")
        item.reason, item.basis = "approved", event["id"]

    def _stop(self, event, item):
        refs = event["reports"]
        require(item.reason == "counterexample" and isinstance(refs, list)
                and len(refs) == 2, "expected two reports on held target")
        a, b = (self.trials[self.reports[r]] for r in refs)
        require(a.target == b.target == event["target"] and a.text == b.text
                and OPERATORS[a.actor] != OPERATORS[b.actor], "incompatible observations")
        expected, actual = run(item.key, a.text)
        require(expected != actual, "expected failure")
        item.reason, item.basis = "stopped", event["id"]
        item.stopped_by = tuple(refs)


def load_trace():
    return decode(Path(__file__).with_name("experience_trace.json").read_text(encoding="ascii"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--at", type=int, help="last event to apply (default 28)")
    parser.add_argument("--revision", default="v1")
    parser.add_argument("--scope", default="sku")
    parser.add_argument("--environment", default="legacy")
    parser.add_argument("--input", help="include evidence for this exact input")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--trace", type=Path, help="path to a synthetic event array")
    args = parser.parse_args()
    events = decode(args.trace.read_text(encoding="utf-8")) if args.trace else load_trace()
    if not isinstance(events, list):
        parser.error("expected an event array")
    head = args.at if args.at is not None else (len(events) if args.trace else 28)
    if not 0 <= head <= len(events):
        parser.error("expected an event array and an in-range cursor")
    node = Replica()
    node.sync(events[:head], head)
    if args.offline:
        node.disconnect()
    key = "import", args.revision, args.scope, args.environment
    result = node.query(*key)
    if args.input is not None:
        result["evidence"] = node.evidence(*key, args.input)
    print(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    main()
