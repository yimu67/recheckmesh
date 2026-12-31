"""RecheckMesh v0.1: local replay of a synthetic catalog, Python 3.10+.

Actor labels and the supplied head are trusted fixtures, not authenticated.
There is no network, consensus, durable storage, or execution of submitted code.
Only the two built-in import methods run. ALLOW applies to one scope and cursor.
"""

import argparse
import json
import sys
from pathlib import Path

STREAM = "catalog"
RULES = {"sku": "preserve_text", "quantity": "integer"}
BASE = {"sku": {"12345", "A102"}, "quantity": {"07", "12"}}
ROLES = {"knowledge": "source", "method": "author", "use": "client-a",
         "feedback": "client-a", "approve": "reviewer", "stop": "reviewer",
         "revoke": "source"}
STATUS = {"approved": "ALLOW", "stopped": "BLOCK", "revoked": "BLOCK"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def decode(payload):
    """Reject ambiguous objects and numeric constants outside JSON."""
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), "duplicate JSON member")
        return result

    def invalid_number(token):
        raise ValueError(f"invalid JSON number {token}")

    return json.loads(payload, object_pairs_hook=unique, parse_constant=invalid_number)


def check(key, text):
    """Return the rule's expected value and the built-in method's actual value."""
    _, revision, scope = key
    require(isinstance(text, str) and text.isascii() and text.isalnum()
            and len(text) <= 64, "expected 1 to 64 ASCII letters or digits")
    if scope == "quantity":
        require(text.isdecimal() and len(text) <= 15, "expected 1 to 15 digits")
        return int(text), int(text)
    actual = (text.lstrip("0") or "0") if revision == "v1" and text.isdecimal() else text
    return text, actual


def target(event):
    return event["method"], event["revision"], event["scope"]


class EventLog:
    """Contiguous replication shared by both profiles. Subclasses apply events."""

    stream = STREAM

    def __init__(self):
        self.seen = {}       # event ID -> canonical payload for redelivery checks
        self.head = 0
        self.fresh = False

    @property
    def cursor(self):
        return len(self.seen)

    def disconnect(self):
        self.fresh = False

    def sync(self, events, head):
        """Accept a contiguous suffix. A partial sync keeps the valid prefix on HOLD."""
        self.disconnect()
        require(type(head) is int and head >= self.head, "head rollback")
        self.head = head
        for event in events:
            try:
                require(event["stream"] == self.stream, "wrong stream")
                eid, seq = event["id"], event["seq"]
                require(isinstance(eid, str) and eid and eid.isascii(), "invalid ID")
                payload = json.dumps(event, sort_keys=True, allow_nan=False)
                if eid in self.seen:
                    require(self.seen[eid] == payload, "conflicting ID")
                    continue
                require(type(seq) is int and seq == self.cursor + 1 and seq <= head,
                        "gap, rollback, or event beyond head")
                self._apply(event)
                self.seen[eid] = payload
            except (KeyError, TypeError) as error:
                raise ValueError("invalid event or missing reference") from error
        self.fresh = self.cursor == head


class Replica(EventLog):
    def __init__(self):
        super().__init__()
        self.rules = {}      # knowledge ID -> scope
        self.revoked = set()
        self.requires = {}   # (method, revision, scope) -> knowledge ID
        self.state = {}
        self.uses = {}
        self.failures = {}
        self.stops = {}

    def _reason(self, key):
        if self.requires.get(key) in self.revoked:
            return "revoked"
        return self.state.get(key, "unknown")

    def query(self, method, revision, scope):
        key = method, revision, scope
        reason = self._reason(key) if self.fresh else "stale"
        return dict(stream=STREAM, cursor=self.cursor, method=method,
                    revision=revision, scope=scope,
                    status=STATUS.get(reason, "HOLD"), reason=reason)

    def _apply(self, event):
        eid, kind = event["id"], event["kind"]
        require(kind in ("knowledge", "method", "use", "feedback", "decision"),
                "unknown kind")
        action = event["action"] if kind == "decision" else kind
        if kind == "decision":
            require(action in ("approve", "stop", "revoke"), "unknown decision")
        require(ROLES[action] == event["actor"], "wrong role")

        if action == "knowledge":
            scope = event["scope"]
            require(RULES[scope] == event["rule"], "unsupported rule")
            self.rules[eid] = scope
        elif action == "revoke":
            require(event["knowledge"] in self.rules, "unknown knowledge")
            self.revoked.add(event["knowledge"])
        elif action == "method":
            self._register(event)
        elif action == "use":
            key = target(event)
            require(self._reason(key) == "approved", "use not allowed")
            check(key, event["input"])
            self.uses[eid] = key, event["input"]
        elif action == "feedback":
            key, text = self.uses[event["use"]]
            expected, actual = check(key, text)
            require(type(event["expected"]) is type(expected)
                    and type(event["actual"]) is type(actual)
                    and (expected, actual) == (event["expected"], event["actual"]),
                    "feedback does not reproduce")
            if expected != actual and self.state[key] == "approved":
                self.failures[eid] = key, text
                self.state[key] = "counterexample"
        elif action == "stop":
            key = target(event)
            failed_key, text = self.failures[event["feedback"]]
            require(self._reason(key) == "counterexample" and key == failed_key,
                    "wrong stop target")
            expected, actual = check(key, text)
            require(expected != actual, "review could not reproduce failure")
            self.stops[key] = event["feedback"]
            self.state[key] = "stopped"
        elif action == "approve":
            key = target(event)
            require(self._reason(key) == "pending", "not a pending method")
            samples = event["samples"]
            needed = BASE[key[2]].copy()
            if key[1] == "v2":
                failure = self.stops[("import", "v1", "sku")]
                needed.update((self.failures[failure][1], "00007"))
            require(isinstance(samples, list) and needed.issubset(samples),
                    "missing regression samples")
            for text in samples:
                expected, actual = check(key, text)
                require(expected == actual, "review failed")
            self.state[key] = "approved"

    def _register(self, event):
        method, rev, deps = event["method"], event["revision"], event["requires"]
        require(method == "import" and rev in ("v1", "v2"), "unsupported method")
        scopes = {"sku", "quantity"} if rev == "v1" else {"sku"}
        require(isinstance(deps, dict) and set(deps) == scopes, "wrong scopes")
        if rev == "v2":
            old = method, "v1", "sku"
            require(event["parent"] == "v1" and self._reason(old) == "stopped"
                    and event["fix"] == self.stops[old]
                    and deps["sku"] == self.requires[old], "invalid fix")
        for scope, kid in deps.items():
            require((method, rev, scope) not in self.state, "duplicate method")
            require(self.rules[kid] == scope and kid not in self.revoked, "invalid dependency")
        for scope, kid in deps.items():
            key = method, rev, scope
            self.requires[key] = kid
            self.state[key] = "pending"


def load_trace():
    return decode(Path(__file__).with_name("trace.json").read_text(encoding="ascii"))


def main():
    events = load_trace()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--at", type=int, choices=range(len(events) + 1))
    parser.add_argument("--method", default="import")
    parser.add_argument("--revision", default="v1")
    parser.add_argument("--scope", default="sku")
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    node = Replica()
    if len(sys.argv) > 1:
        head = len(events) if args.at is None else args.at
        node.sync(events[:head], head)
        if args.offline:
            node.disconnect()
        print(json.dumps(node.query(args.method, args.revision, args.scope)))
        return

    def show(rev, scope):
        result = node.query("import", rev, scope)
        detail = ""
        if result["status"] == "ALLOW":
            text = "00123" if scope == "sku" else "07"
            expected, actual = check(("import", rev, scope), text)
            detail = f"  {text!r} -> {actual!r}"
            if actual != expected:
                detail += " (mismatch, output withheld)"
        print(f"{node.cursor:>2}  import {rev} {scope:<8} {result['status']:<5} "
              f"{result['reason']}{detail}")

    print("Synthetic catalog | cursor, target, status, reason")
    for head in (5, 7, 8, 9, 10, 11):
        node.sync(events[node.cursor:head], head)
        show("v1" if head < 9 else "v2", "sku")
        if head in (8, 11):
            show("v1", "quantity")
        if head == 5:
            node.disconnect()
            show("v1", "sku")


if __name__ == "__main__":
    main()
