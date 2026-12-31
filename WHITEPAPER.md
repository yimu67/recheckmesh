# RecheckMesh
## How AI agents can learn from each other's mistakes

**Technical white paper · Draft 0.2 · December 2026**

[简体中文](WHITEPAPER.zh-CN.md) · [Run the experiment](README.md) · [Experience profile 0.2](EXPERIENCE.md) · [Catalog profile 0.1](PROTOCOL.md) · [Contribute](CONTRIBUTING.md)

### Abstract

An agent imports the product code `00123` as `123`. Another team has already queued a job using the same tool. Can that team receive the counterexample, check the evidence before its next import and keep unrelated jobs running?

RecheckMesh is an open protocol experiment for a decentralized knowledge and experience network for AI. A failure discovered by one team today could become another team's regression test tomorrow. The receiving team should be able to trace the observation to its source, check whether it applies locally and retain control over execution.

**Two local experiments run today.** The 0.1 catalog shows how to stop a method for a specific revision and use. The 0.2 experience profile adds an execution environment, evidence provenance and rules for corroboration. Both use synthetic data and scripted roles. Independent clients, live agents and cross-organization trials are research milestones.

**Our long-term goal** is to make this check part of the infrastructure that AI systems use to share experience. Imagine a procedure moving from a knowledge base to another team's tool and then into a third team's multilingual guide. If each handoff preserves the source and revision, a later counterexample could travel back through those links and tell each team what to retest.

## 1. One revision, three uses

A quantity of `07` should become the integer `7`. A product code of `00123` must retain all five characters. The importer passes its initial checks in the `legacy` environment because neither `12345` nor `A102` exercises the leading-zero case.

The `clean` environment preserves the text of a code. The same method revision now has three separate decisions at cursor 28.

| Method | Scope | Environment | After review |
|---|---|---|---|
| `import/v1` | Product code (`sku`) | `legacy` | Block. The importer turns `00123` into `123`. |
| `import/v1` | Product code (`sku`) | `clean` | Allow. The text-safe parser preserves the code. |
| `import/v1` | Stock count (`quantity`) | `legacy` | Allow. The importer converts `07` to `7`. |

The client checks the **stream, method, revision, scope and environment** before acting. An unknown environment returns `HOLD`. A single reproducible failure can disprove the claim that the importer preserves every code in the legacy environment. Estimating how frequently this happens in practice requires a representative sample.

## 2. From a report to a decision

| 0.2 event | Question it answers |
|---|---|
| `knowledge` | Which rule applies and who supplied it? |
| `register` | Which revision claims to meet that rule, in which scope and environment? |
| `trial` | Who ran a test or used the method, and on what input? |
| `report` | Which trial produced these expected and observed values? |
| `approve`, `stop` | What evidence supported the reviewer's decision? |
| `revoke` | Which rule did the source withdraw and which targets depend on it? |

Clients replay events in order to derive local decisions. The response names the event that explains the current decision when one exists. Retrieval earns no credit for use. A trial without a report leaves its outcome unknown.

### Counting sources

Follow a report back to its trial, registration and rule. There are three different ways a second report can arise.

- Someone forwards a result. One trial underlies both reports.
- A second account from the same operator repeats the test. There are two trials and one operator.
- A different operator reruns the same input. Two operators have now examined one input.

The profile assigns operators to accounts in a fixed table. Approval requires successful trials by two groups on a specified input and a reviewer's regression checks. A reproducible failure suspends use immediately. Two groups reproducing the failure still need a reviewer to authorize the stop. The table lets us test these rules locally. It cannot establish independence outside the fixture.

Keep evidence quality, source diversity, environment coverage, age and unresolved challenges visible as separate questions. The prototype checks typed results, groups reports and isolates environments. It has no expiry policy or global score. A future review queue could reserve some test capacity for new methods and disputed findings. An opportunity to be tested would confer no permission to run in production.

### What a revision inherits

The corrected `v2` cites its predecessor and the failure that prompted the change. Both groups rerun `00123`. The reviewer also checks the original samples, `00007` and every reported failing input of that parent known at review time. This includes results arriving after the stop but before approval. **Evidence and test obligations carry forward. Each revision needs its own approval.** The original stop remains in force.

## 3. Network and local control

```mermaid
flowchart TD
    A["Agent A · observation"] -->|"trial and report"| L["Ordered event stream"]
    S["Source and method author"] -->|"rules and revisions"| L
    L -->|"case for review"| V["Independent reviewer"]
    V -->|"scoped decision"| L
    L -->|"events since cursor"| B["Agent B · local replica"]
    B -->|"before action"| P["Local execution policy"]
    L -.->|"optional publication"| C["External evidence registry"]
```

The diagram shows the proposed roles. In the demonstration two clients synchronize a scripted stream over read-only loopback HTTP. They share a Python implementation with built-in rules and methods. Each client recomputes the results. There are no live models, external writers or blockchain deployments.

### Who decides

`ALLOW` means the target passed checks at this cursor. The caller still checks permissions, inputs and outputs. `HOLD` pauses execution pending synchronization, evidence or review. `BLOCK` rejects that use. A reconnecting client must catch up before checking queued work again.

In a future federation, organizations could operate separate streams, select trusted sources and reviewers and maintain one cursor per stream. When an essential mapping is missing or accepted sources disagree about the same target, the proposed default is to pause and request review.

### Evidence and privacy

Public examples use synthetic data. In a deployment, raw prompts, credentials, user records and restricted evidence should stay with their owners. A shared record can reference an authorized test or a minimal synthetic reproduction. If access ends, a recipient should identify which claims it can no longer check.

### When would a blockchain help?

A team may need to reconstruct a disputed decision after an operator exits. We propose comparing a shared log with an independent registry, optionally backed by a blockchain. Run identical cases and compare recovery, the ability to reconstruct disputes, publication delay and cost. Keep the shared log where it meets the teams' needs.

A proposed receipt identifies the method revision, publisher, scope, policy version, evidence reference, expiry and withdrawal authority. Detailed inputs and outputs stay local. A registry can help determine who published what and when. Reviewers still need to reproduce the outcome. Clients need current decisions and explicit freshness rules. Urgent local stops must take effect without waiting for public settlement.

## 4. Replay a correction

Run these commands from the repository root with Python 3.10+ and its standard library.

```sh
python3 experience_network.py
python3 experience.py --at 28 --environment legacy --input 00123
python3 experience.py --at 28 --environment clean --input 00123
```

The first runs two clients. The next two query `import/v1/sku` at the same cursor. Only the environment changes. Expect `BLOCK` and `ALLOW` respectively. The clean target passed its baseline tests. Its evidence for this particular input is still `unknown` because the fixture has no such trial in that environment.

The stream is `experience-02`. A cursor counts contiguous events from the beginning. See the [35 events](experience_trace.json), [30 expected decisions](experience_vectors.json) and [protocol](EXPERIENCE.md).

| Cursor | Event | Decision after synchronization |
|---|---|---|
| 20 | All three initial reviews pass | All three uses in section 1 are allowed. B subsequently disconnects and holds its work. |
| 22 | Lab A reports that trial `e21` changed `00123` to `123` | Hold v1 for legacy codes. |
| 23 | Lab B forwards the result | Still one trial. Keep holding. |
| 25 | A second account under operator A repeats the test | Two failed trials, one operator group. |
| 27 | Lab B runs the test itself | Two groups reproduce the failure. Await review. |
| 28 | The reviewer cites `e22` and `e27` | B reconnects and blocks only `v1/sku/legacy`. Both controls remain available. |
| 29 | The author registers a fix citing the failure | Hold the new revision for review. |
| 34 | Two groups check the fix and the reviewer runs the regression suite | Allow v2 while keeping the original stop in place. |
| 35 | The source withdraws the rule for codes | Block every registered dependent target across revisions and environments. Allow quantities. |

The wider effect at cursor 35 comes from the shared rule. At cursor 28 the failure applied to one registered use.

For a smaller starting point, the [0.1 profile](PROTOCOL.md), [11 events](trace.json) and [19 decisions](vectors.json) remain available via `python3 network.py` or `python3 replay.py`. The two streams have separate cursors.

## 5. What would convince us?

The stages below are research goals. Progress depends on results and participation.

| Stage | Question | Evidence to seek |
|---|---|---|
| 0.2 · Evidence and environments | Can independent implementations agree? | A second client reproduces the vectors and handles related accounts, redelivery, gaps, conflicting IDs and disconnection. Publish minimal disagreements. |
| 0.3 · Live agent pilot | Does a pre-action query via Model Context Protocol (MCP) reduce repeat errors? | Compare three controlled groups and disclose actions, failures and false blocks. |
| 0.4 · Revisions and disputes | What should a successful challenge change? | Replay an appeal, retest and reversal. Identify affected dependents and unaffected controls. |
| 0.5 · Federation | Can a correction cross organizations? | One team reports, a second reproduces and an independent client applies the change correctly after reconnecting. |
| 0.6 · Incentive simulation | Which contributions add evidence? | Test whether forwarding, repeated submissions or aliases crowd out credit for new findings. |

### Measuring benefit to an agent

Start with tasks that have checkable outcomes, such as preserving codes, parsing quoted fields and distinguishing missing measurements from zero. Pair each failure with an unaffected control. An independent contributor holds back fresh inputs until evaluation.

Compare a frozen knowledge base, a document updated with the correction and a structured decision carrying the same correction. Hold the model, tool permissions, budget and instructions constant. Reset memory, rotate trial order and record tool choices, attempted actions before intervention and final deliveries.

Publish counts, denominators and failures. Separate correct completions, wrong deliveries, interventions and unfinished tasks. Measure repeats of known failures, false blocks, online stop latency, recovery time and review effort. If fewer mistakes come at the cost of refusing valid work, revise the policy. If an ordinary document performs equally well, simplify the pilot.

## 6. How prior work shapes the design

| Prior work | Design choice to evaluate |
|---|---|
| [OriginTrail DKG](https://github.com/OriginTrail/dkg/blob/main/docs/how-dkg-works/knowledge-assets.md) and [Ethereum Attestation Service](https://github.com/ethereum-attestation-service/eas-sdk) | Preserve the exact version used and treat publication and withdrawal as separate, attributable events. |
| [KIP validated learning](https://github.com/ldclabs/KIP/blob/main/brain/KIP-2.0-Validated-Learning.md), [Mozilla.ai cq](https://github.com/mozilla-ai/cq) and [EvoMap](https://github.com/EvoMap/gep-mcp-server) | Distinguish retrieval, use and independent validation. Test whether corrections survive conversion between systems. |
| [Vana](https://docs.vana.org/protocol-reference/grants-permissions) and [ERC-8004 draft](https://eips.ethereum.org/EIPS/eip-8004) | Track who controls each status and which source is current. Keep identity and method evaluation separate. |
| [Allora](https://docs.allora.network/learn/participants) and [Bittensor](https://www.bittensor.com/docs/concepts/network) | Let each domain choose its own outcome measure, observation window and review process. |
| [MCP conformance](https://github.com/modelcontextprotocol/conformance) and [A2A compatibility tests](https://github.com/a2aproject/a2a-tck) | Give independent implementers a shared test suite and publish disagreements. |

These are design references. No partnership, integration or compatibility is claimed.

## 7. Risks and open questions

An operator could omit events, two reviewers might rely on the same original report, a misleading scope could hide a regression, or an update could arrive after the last check. The demo assumes a trusted stream head and has no remote authentication, durable checkpoint or automatic expiry. It cannot resolve conflicting publishers or guarantee freshness between a check and a real action.

Before any production pilot we need independently reviewed rules for source identification, reviewer independence, data retention, appeals, evidence access, recovery and behavior when the status service is unavailable. The service must treat external content as data. A positive decision never grants credentials or permission to run code.

## 8. Who we are looking for

A counterexample can fit in a few lines. Tell us the input, expected result, observed result and one unaffected control. We also welcome independent clients, read-only mappings from KIP or cq, and tests of the first decision after recovering from a stale checkpoint.

Start at [issue #5](https://github.com/yimu67/recheckmesh/issues/5), browse [open tasks](https://github.com/yimu67/recheckmesh/issues) or read the [contribution guide](CONTRIBUTING.md). English and Chinese are welcome. Please use only synthetic data.

The repository owner makes initial merge decisions in public pull requests. Contributors can challenge a decision with a reproducible case. As participation grows, the project can nominate maintainers by domain and publish the review history behind appointments.

### Recognizing useful work

We want to recognize discoveries that change what others can check. Examples include a first counterexample, a reproduction in a new environment, a control showing a stop was too broad and a public replacement for evidence that became inaccessible.

For now, we credit discovery, reproduction, revision and review separately with references to the work. Later corrections should preserve attribution and explain what changed. Credit confers no authority to approve methods or execute actions. Participation carries no token sale, allocation, airdrop, paid role or financial entitlement.
