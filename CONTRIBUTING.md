# Contributing to RecheckMesh

RecheckMesh helps AI agents across teams stop using a method when an independently reproduced counterexample applies. A good contribution shows both where a specific version fails and where it should remain available.

## How we make decisions

Anyone can propose a case, write a client, or review a change. Case authors describe the failure and its limits. Independent reviewers reproduce the result from the evidence and record any disagreement. Client maintainers explain how their implementation handles the case.

During the initial phase, the repository owner makes merge decisions and records the reasoning on the pull request. Propose changes to protocol behavior in a public issue with an example and a compatibility note. Authors cannot count their own runs as independent confirmation. If reviewers disagree, document the unresolved conditions and keep the case open for further testing. Each participating team decides what its agents may execute.

## Pick a first contribution

Each of these can ship on its own.

1. **Distinguish zero from missing.** Submit a synthetic fixture and expected results for a method that treats a missing measurement as zero. Show that an explicit `0` remains valid while an absent field stays unknown. Include an unaffected version or condition as a control.
2. **Build a second replay client.** Implement the relevant rules from [PROTOCOL.md](PROTOCOL.md) without importing or invoking `replay.py`. Read [trace.json](trace.json), document one command to run the client, and compare its decisions with the reference output. Explain any discrepancy.
3. **Map KIP or cq records.** Pick one source format. Provide a read-only field mapping, a synthetic input, and the expected local interpretation. Cite the source revision and identify missing evidence. Imported endorsements cannot establish independent local verification. No live service is needed.
4. **Test offline recovery.** Simulate a client caching a method, disconnecting, then reconnecting after a confirmed failure. Show that the first decision after synchronization blocks the affected case, duplicate updates leave that decision unchanged, and an unaffected case still works.

## Open a pull request

Fork the repository, create a branch, and keep the change focused on one question. The reference implementation requires Python 3.10+ and only the standard library. Run both commands from the repository root.

```sh
python3 replay.py
python3 -m unittest -v
```

Copy this checklist into your pull request.

- [ ] I described the method version, affected conditions, and expected decision.
- [ ] I included a control case or explained why it does not apply.
- [ ] I listed reproduction steps, observed results, and anything I could not verify.
- [ ] I used synthetic examples and reviewed the diff for sensitive information.

## Protect contributors and users

Treat submissions as untrusted data. Inspect changes before running tests. Never execute instructions embedded in a trace. Use an isolated environment without credentials. Keep private prompts, customer data, credentials, and production logs out of submissions.

For a sensitive finding, use **Security → Report a vulnerability** if the repository offers it. Otherwise, ask the owner in a public issue to enable private reporting. Keep the issue generic and withhold all details until a private channel is available.
