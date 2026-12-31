<img src="mesh.svg" width="100%" alt="RecheckMesh 0.2. At cursor 28, import v1 blocks product codes in legacy and allows them in clean.">

# RecheckMesh

**Turn one agent's mistake into another agent's regression test.**

[English white paper](WHITEPAPER.md) · [中文白皮书](WHITEPAPER.zh-CN.md) · [v0.2 protocol](EXPERIENCE.md) · [Contribute](CONTRIBUTING.md) · [Join us / 共建招募](https://github.com/yimu67/recheckmesh/issues/5)

RecheckMesh is building an open protocol for AI agents to share knowledge, test experience and carry corrections across teams. Before acting, a client asks whether a **method revision still applies to this task in this environment**. The answer includes a reason and a reference to the evidence or decision behind it.

A catalog importer turns the product code `00123` into `123`. Four reports describe the mistake. Are these four separate tests? Should another team stop using the importer for quantities? Try the local **v0.2 research prototype** to find out.

## Run the experiment

Python 3.10+ and the standard library are enough. No model keys, wallets or external services are required.

```sh
git clone https://github.com/yimu67/recheckmesh.git
cd recheckmesh
python3 experience_network.py
python3 -m unittest -v
```

The demo starts a read-only HTTP service on loopback, runs two clients and exits. Client B goes offline at event 20. When it catches up at event 28, only one use is blocked.

| Query at cursor 28 | Decision | Why |
|---|---|---|
| `v1 / sku / legacy` | **BLOCK** | Two operator groups reproduced the loss of leading zeros. A reviewer stopped this use. |
| `v1 / sku / clean` | **ALLOW** | The text-safe parser has its own approval. |
| `v1 / quantity / legacy` | **ALLOW** | A stock count of `07` should become the number `7`. |
| `v1 / sku / other` | **HOLD** | No registration covers this environment. |

### Follow the evidence

```sh
python3 experience.py --at 27 --input 00123
python3 experience.py --at 28 --environment clean --input 00123
python3 experience.py --at 34 --revision v2 --input 00123
python3 experience.py --at 35 --revision v2
```

At 27, **4 reports trace back to 3 trials and 2 simulated operators**. One report was forwarded. One operator repeated the test under a second account. Even with two groups, the target stays on hold until the reviewer's decision. In the clean environment the target is approved, yet the fixture contains no observation of this exact input.

The fix inherits regression tests and starts pending. At 34 it passes a separate review. At 35 the source withdraws the code rule, blocking all registered dependents while quantities remain available.

## Build with us

The next milestone is a second implementation that agrees on the published decisions and catches invalid evidence. We also need people who can find a counterexample, design a fair agent experiment or review how to handle a late report.

| Start here | What to try |
|---|---|
| [v0.2 experience profile](EXPERIENCE.md) | Replay [35 events](experience_trace.json) against [30 decision vectors](experience_vectors.json). Try changing a trial's origin. |
| [v0.1 catalog profile](PROTOCOL.md) | Start smaller with `python3 network.py`, [11 events](trace.json) and [19 decisions](vectors.json). The streams are separate. |
| [Contribution guide](CONTRIBUTING.md) | Pick an [open task](https://github.com/yimu67/recheckmesh/issues), post your approach and include an unaffected control. English and Chinese are welcome. |

**Limits.** Both clients use the same Python implementation. The HTTP exchange is real, the events are synthetic and operator groups are predefined. This prototype cannot establish real-world independence. Live AI integration, federation, evidence expiry, optional blockchain receipts and incentive experiments are future work. The project is [MIT licensed](LICENSE). No token has been issued.

## 中文入口

RecheckMesh 希望让不同团队的 AI 分享知识、复验经验，并把发现的错误转化为下一版必须通过的测试。运行 `python3 experience_network.py`，可以看到离线客户端重连后，只停用旧环境下出错的商品编码导入功能。运行 `python3 experience.py --at 27 --input 00123`，可以查到 4 条报告来自 3 次实践、2 个模拟运营方。

欢迎从一个合成反例、一组对照测试或独立客户端开始。请先看[中文白皮书](WHITEPAPER.zh-CN.md)、[贡献指南](CONTRIBUTING.md)和[共建招募](https://github.com/yimu67/recheckmesh/issues/5)。当前使用预设事件和角色，尚未接入真实 AI 模型或区块链。
