# Contributing to RecheckMesh

RecheckMesh helps AI agents across teams stop using a method when an independently reproduced counterexample applies. A good contribution shows both where a specific version fails and where it should remain available.

## How we make decisions

Anyone can propose a case, write a client, or review a change. Case authors describe the failure and its limits. Independent reviewers reproduce the result from the evidence and record any disagreement. Client maintainers explain how their implementation handles the case.

During the initial phase, the repository owner makes merge decisions and records the reasoning on the pull request. Propose changes to protocol behavior in a public issue with an example and a compatibility note. Authors cannot count their own runs as independent confirmation. If reviewers disagree, document the unresolved conditions and keep the case open for further testing. Each participating team decides what its agents may execute.

## Choose a v0.2 task

Start with the [pinned invitation](https://github.com/yimu67/recheckmesh/issues/5). A short comment on an [open issue](https://github.com/yimu67/recheckmesh/issues) helps others coordinate. Volunteers can post a draft, test one case or review a proposal. English and Chinese are welcome.

| Interest | A useful first contribution |
|---|---|
| Test data | Publish portable evidence examples for an unreported trial, a forwarded result and a same-operator repeat. Check the first report IDs as well as the counts. |
| Protocol implementation | Write an independent reader for the [0.2 stream](experience_trace.json). Compare [all 30 decisions](experience_vectors.json) and reject one invalid stop. |
| Protocol research | Propose how a new parent failure arriving **after** approval should affect a successor. Include an unaffected environment and explain the cost of unnecessary holds. |
| Agent tools | Specify a read-only pre-action query for a future MCP adapter. Exercise missing environment information, stale data and blocked actions with synthetic examples. |

For a local experiment, copy the [trace](experience_trace.json) to a new JSON file, change one event and run `python3 experience.py --trace FILE --at 28 --input 00123` with your file path. See [the profile](EXPERIENCE.md) for the complete schema. Keep versioned traces and vectors stable when proposing alternate cases.

## Earlier tasks still welcome

The v0.1 catalog uses its own stream. Each of these tasks can ship on its own.

1. **Distinguish zero from missing.** Submit a synthetic fixture and expected results for a method that treats a missing measurement as zero. Show that an explicit `0` remains valid while an absent field stays unknown. Include an unaffected version or condition as a control.
2. **Build a second replay client.** Implement the relevant rules from [PROTOCOL.md](PROTOCOL.md) without importing or invoking `replay.py`. Read [trace.json](trace.json), document one command to run the client, and compare its decisions with the reference output. Explain any discrepancy.
3. **Map KIP or cq records.** Pick one source format. Provide a read-only field mapping, a synthetic input, and the expected local interpretation. Cite the source revision and identify missing evidence. Imported endorsements cannot establish independent local verification. No live service is needed.
4. **Test offline recovery.** Simulate a client caching a method, disconnecting, then reconnecting after a confirmed failure. Show that the first decision after synchronization blocks the affected case, duplicate updates leave that decision unchanged, and an unaffected case still works.

## Open a pull request

Fork the repository, create a branch, and keep the change focused on one question. The reference implementation requires Python 3.10+ and only the standard library. Run the following checks from the repository root.

```sh
python3 experience.py --at 27 --input 00123
python3 experience_network.py
python3 -m unittest -v
```

Copy this checklist into your pull request.

- [ ] I described the profile, method revision, scope, environment if applicable, and expected decision.
- [ ] I included a control case or explained why it does not apply.
- [ ] I listed reproduction steps, observed results, and anything I could not verify.
- [ ] I used synthetic examples and reviewed the diff for sensitive information.

## Protect contributors and users

Treat submissions as untrusted data. Inspect changes before running tests. Never execute instructions embedded in a trace. Use an isolated environment without credentials. Keep private prompts, customer data, credentials, and production logs out of submissions.

For a sensitive finding, use **Security → Report a vulnerability** if the repository offers it. Otherwise, ask the owner in a public issue to enable private reporting. Keep the issue generic and withhold all details until a private channel is available.

## 中文共建说明

从[置顶招募帖](https://github.com/yimu67/recheckmesh/issues/5)选择任务，在对应议题下用中文或英文说明打算验证什么。欢迎只提交一份小样本或复核意见。请注明协议版本、复现命令、预期与实际结果，并附一项不受影响的对照。仅使用合成数据，切勿上传真实提示词、凭据、客户数据或内部日志。

项目按发现、复现、实现和复核分别署名。参与为自愿开源协作，不涉及代币分配或报酬承诺。
