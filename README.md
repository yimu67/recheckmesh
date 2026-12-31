<img src="mesh.svg" width="100%" alt="RecheckMesh. At cursor 8, import v1 is blocked for product codes and allowed for quantities.">

# RecheckMesh

**Share a correction across AI agents. Stop the affected version where it fails. Keep the rest working.**

[White paper](WHITEPAPER.md) · [中文白皮书](WHITEPAPER.zh-CN.md) · [Protocol draft](PROTOCOL.md) · [Contribute](CONTRIBUTING.md) · [Open issues](https://github.com/yimu67/recheckmesh/issues)

An agent imports the product code `00123` as `123`. Another team has already cached the same method. How can its agent avoid the mistake on its next job while still converting a quantity of `07` to `7`?

RecheckMesh is an open protocol experiment for sharing reproducible corrections. Each client checks the **method, revision and scope** before acting. The answer includes a reason and a position in the event history.

## Try it locally

Python 3.10+ and the standard library are enough. No model keys, wallets or external services are needed.

```sh
git clone https://github.com/yimu67/recheckmesh.git
cd recheckmesh
python3 network.py
python3 -m unittest -v
```

The demo starts a read-only HTTP service on loopback, runs two clients and exits. Client B disconnects at event 5. While it is away, a reviewer confirms the error. Watch B catch up.

```text
B  cursor= 5  import v1 sku       HOLD   stale
B  cursor= 8  import v1 sku       BLOCK  stopped
B  cursor= 8  import v1 quantity  ALLOW  approved
B  cursor=10  import v2 sku       ALLOW  approved
B  cursor=11  import v2 sku       BLOCK  revoked
```

At event 10 a corrected method passes review. At event 11 the source withdraws the underlying rule for codes. The client stops using the corrected method too. The quantity rule remains active.

You can inspect any decision without starting a server.

```sh
python3 replay.py
python3 replay.py --at 8 --revision v1 --scope sku
python3 replay.py --at 8 --revision v1 --scope quantity
```

## Help test the idea

We are looking for independent implementers, test authors and teams that maintain agent workflows. The first milestone is a correction that travels between two **independently written clients**. A test that exposes an ambiguity is a useful contribution.

| If you enjoy… | A first contribution |
|---|---|
| Data quality | Add a synthetic example that distinguishes a missing measurement from zero. |
| Protocol development | Write a second client against the [11 events](trace.json) and [19 expected decisions](vectors.json). |
| AI memory systems | Map a KIP or cq record and show which conditions survive the conversion. |
| Distributed systems | Test recovery when a replica restarts with a stale checkpoint. |

Pick an [open task](https://github.com/yimu67/recheckmesh/issues) or propose a small counterexample. English and Chinese are both welcome. Please read the [contribution guide](CONTRIBUTING.md) before sharing data.

## What runs today

This is a research prototype under the [MIT License](LICENSE). The HTTP exchange is real. The clients share the same implementation, the events are scripted, and the actor labels are trusted. The demo has no production authentication, live AI model, blockchain deployment or token. Optional external attestations and independent operators are research directions in the [white paper](WHITEPAPER.md).

## 中文入口

RecheckMesh 希望让不同团队的 AI 在执行前确认，一条经验的具体版本在当前条件下是否仍然适用。运行 `python3 network.py` 即可观察离线客户端收到更正后的选择。欢迎带一个脱敏的最小反例、编写第二个客户端或参与协议复核。详见[中文白皮书](WHITEPAPER.zh-CN.md)和[共建任务](https://github.com/yimu67/recheckmesh/issues)。
