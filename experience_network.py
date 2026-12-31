"""Run two v0.2 replicas against a read-only HTTP fixture on loopback.

The replicas share one implementation and trust the scripted stream head.
A second copy of a decision does not count as independent verification.
"""

import argparse

import network
from experience import STREAM, Replica, load_trace

PATH = network.stream_path(STREAM)


def running_experience(events):
    return network.running_catalog(events, stream=STREAM)


def pull(node, port, timeout=2):
    network.pull(node, port, timeout, stream=STREAM)


def report(name, node, revision="v1", scope="sku", environment="legacy"):
    result = node.query("import", revision, scope, environment)
    print(f"{name}  cursor={node.cursor:2}  import {revision} {scope:<8} {environment:<6}"
          f"  {result['status']:<5} {result['reason']}")


def demo(events):
    a, b = Replica(), Replica()
    with running_experience(events) as server:
        port = server.server_port
        print(f"Read-only synthetic stream: http://{network.HOST}:{port}{PATH}?after=0")
        for head in (20, 22, 28, 34, 35):
            if head == 22:
                b.disconnect()
            server.advance(head)
            pull(a, port)
            if head != 22:
                pull(b, port)
            revision = "v2" if head >= 34 else "v1"
            report("A", a, revision)
            report("B", b, revision)
            if head in (28, 35):
                report("B", b, environment="clean")
                report("B", b, scope="quantity")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve", action="store_true",
                        help="serve the complete trace on loopback until interrupted")
    args = parser.parse_args()
    events = load_trace()
    if args.serve:
        network.serve(events, stream=STREAM)
    else:
        demo(events)


if __name__ == "__main__":
    main()
