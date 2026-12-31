"""RecheckMesh loopback demo with one scripted event stream and two replicas.

Both clients use the same Python implementation. The service is read-only
and its head is trusted. No model, identity service, or consensus is involved.
"""

import argparse
import json
import re
import threading
from contextlib import contextmanager
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from replay import STREAM, Replica, decode, load_trace

HOST = "127.0.0.1"


def stream_path(stream):
    return f"/v0/streams/{stream}/events"


PATH = stream_path(STREAM)


class EventHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self, status, body):
        payload = json.dumps(body, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        path, _, query = self.path.partition("?")
        if path != stream_path(self.server.stream):
            return self.respond(404, {"error": "unknown stream or path"})
        match = re.fullmatch(r"after=([0-9]{1,18})", query)
        if not match:
            return self.respond(400, {"error": "expected ?after=N"})
        after = int(match[1])
        # Read the head once so an advance cannot split this snapshot.
        head = self.server.head
        if after > head:
            return self.respond(409, {"error": "cursor ahead of stream"})
        self.respond(200, {"stream": self.server.stream, "head": head,
                           "events": self.server.events[after:head]})


class Catalog(ThreadingHTTPServer):
    def __init__(self, events, *, stream=STREAM):
        self.stream = stream
        self.events = tuple(events)
        self.head = 0
        super().__init__((HOST, 0), EventHandler)

    def advance(self, head):
        """Advance the fixture locally. There is no HTTP write endpoint."""
        if type(head) is not int or not self.head <= head <= len(self.events):
            raise ValueError("invalid fixture head")
        self.head = head


@contextmanager
def running_catalog(events, *, stream=STREAM):
    with Catalog(events, stream=stream) as server:
        worker = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        worker.start()
        try:
            yield server
        finally:
            server.shutdown()
            worker.join()


def pull(replica, port, timeout=2, *, stream=STREAM):
    """Fetch the complete suffix or raise, leaving a failed client on HOLD."""
    replica.disconnect()
    after = replica.cursor
    connection = HTTPConnection(HOST, port, timeout=timeout)
    try:
        connection.request("GET", f"{stream_path(stream)}?after={after}")
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError(f"stream returned HTTP {response.status}")
        body = decode(response.read())
    finally:
        connection.close()
    if not isinstance(body, dict) or body.get("stream") != stream:
        raise ValueError("unexpected stream")
    head, events = body.get("head"), body.get("events")
    if type(head) is not int or not isinstance(events, list) or len(events) != head - after:
        raise ValueError("incomplete event range")
    for seq, event in enumerate(events, after + 1):
        if not isinstance(event, dict) or event.get("seq") != seq:
            raise ValueError("noncontiguous event range")
    replica.sync(events, head)


def demo(events):
    a, b = Replica(), Replica()
    with running_catalog(events) as server:
        print(f"Read-only synthetic stream: http://{HOST}:{server.server_port}{PATH}?after=0")

        def report(name, node, revision="v1", scope="sku"):
            result = node.query("import", revision, scope)
            print(f"{name}  cursor={node.cursor:2}  import {revision} {scope:<8}"
                  f"  {result['status']:<5}  {result['reason']}")

        for head in (5, 7, 8, 10, 11):
            server.advance(head)
            revision = "v1" if head <= 8 else "v2"
            pull(a, server.server_port)
            report("A", a, revision)
            if head == 7:
                b.disconnect()
            else:
                pull(b, server.server_port)
            report("B", b, revision)
            if head in (8, 11):
                report("B", b, "v1", "quantity")


def serve(events, *, stream=STREAM):
    """Expose a single complete fixture on a temporary loopback port."""
    with Catalog(events, stream=stream) as server:
        server.advance(len(events))
        print(f"http://{HOST}:{server.server_port}{stream_path(stream)}?after=0", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve", action="store_true",
                        help="serve the complete trace on loopback until interrupted")
    events = load_trace()
    if parser.parse_args().serve:
        serve(events)
    else:
        demo(events)


if __name__ == "__main__":
    main()
