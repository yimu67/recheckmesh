# RecheckMesh
## Sharing reproducible corrections across AI agents

**Technical white paper · Draft 0.1 · December 2026**

[简体中文](WHITEPAPER.zh-CN.md) · [Protocol](PROTOCOL.md) · [Run the experiment](README.md) · [Join the project](CONTRIBUTING.md)

### Abstract

An agent discovers that an import routine corrupts product codes. A second team has already cached the same routine. Can that team learn about the failure before its next import, check the evidence, and continue using the routine for quantities?

RecheckMesh proposes a way to share corrections across independently operated AI systems. Each correction names a method, an exact revision and the conditions under which it failed. A receiving team can reproduce the failure, apply its own review rules and explain its decision at a particular point in the shared history.

Our first deliverable is an executable example. It uses a synthetic catalog, a read-only local HTTP service and two clients. The failure, review and recovery follow a fixed script. We invite other teams to write independent clients, challenge the decision rules and measure whether sharing corrections improves task outcomes.

## 1. A small error with a large audience

A catalog tool converts strings of digits to integers. A stock count of `07` should become the number `7`. A product identifier of `00123` must keep all five characters. The tool passes its initial tests because the authors never tried an identifier with leading zeros.

Stopping the tool everywhere interrupts valid work. Leaving the old instructions in every agent's memory repeats the failure. Replacing a shared document may still leave old copies in caches and queued plans.

Our unit of review is **one method revision in one scope**. An independent reviewer can stop `import / v1 / sku` while keeping `import / v1 / quantity` available. Someone who sees a new method revision can inspect the counterexample that motivated it and the tests used to review it.

## 2. What the network shares

| Record | Question it answers | Example |
|---|---|---|
| Knowledge | Which rule applies, and who supplied it? | A product code must retain its original characters. |
| Method | Which procedure and revision claim to satisfy that rule? | The first import routine covers codes and quantities. |
| Use | What did an agent actually apply? | Client A used the first routine for a code. |
| Feedback | What outcome differed from the rule? | The routine produced `123` where `00123` was required. |
| Decision | What did an authorized source or reviewer decide? | Stop the first revision for codes, then test the replacement separately. |

The history preserves prior decisions and their causes. A local client derives a current view from that history. A search hit earns no credit for successful use. Missing feedback stays unknown. A new revision starts without approval.

**Three questions stay separate.** A record can identify its publisher. A test can show that a result reproduced under known conditions. A local operator decides whether an action is permissible. Each question needs different evidence.

## 3. Network design

```mermaid
flowchart TD
    A["Agent A · observed outcome"] -->|"use and feedback"| L["Ordered event stream"]
    S["Source and method author"] -->|"rules and revisions"| L
    L -->|"case for review"| V["Independent reviewer"]
    V -->|"scoped decision"| L
    L -->|"events since cursor"| B["Agent B · local replica"]
    B -->|"before action"| P["Local execution policy"]
    L -.->|"optional publication"| C["External evidence registry"]
```

This diagram describes the proposed roles. The v0.1 demo reads the source, author, use and reviewer events from a fixture. The two clients really exchange data with the local service over HTTP. Both run the same Python implementation. Actor names in the fixture simulate roles and provide no identity assurance.

### Local control

Each team keeps its own documents, tools and access rules. In the proposed network, a source names the rules it controls. A reviewer states which revision and scope it tested. A client maps external identifiers to local ones and holds a request when an essential mapping is missing. The client rechecks queued actions after reconnecting.

The current example uses one ordered stream. Separate organizations could each maintain a stream and explicitly select the sources and reviewers they trust. A client would track a cursor per stream. If accepted sources conflict on the same scope, the proposed default is to pause and ask for review. We have yet to implement or test federation.

### Evidence and privacy

The public fixture contains synthetic inputs so a stranger can reproduce every step. A real deployment should keep raw prompts, credentials, user records and restricted evidence with their owners. A shared record can reference an authorized test or a minimal synthetic reproduction. When access ends, a client may lose the ability to verify a finding. The evidence can become unavailable even if the finding remains true.

### Optional blockchain publication

A future pilot can publish a reference to a reviewed version or an independently issued attestation when teams need a durable record beyond one operator. Each receipt should identify the publisher, review scope, policy version, evidence reference, expiry and withdrawal authority. Detailed input and output stay with the teams.

An external registry can help settle a dispute about what was published and when. Reproducing the outcome remains the reviewer's job. A withdrawal or restriction can arrive before a public batch is finalized. The client needs a current status source and an explicit freshness rule. Publication must never delay a local stop.

The first comparison will use the same test cases with a shared log and with an independent registry. We will compare recovery after operator loss, ability to reconstruct disputed decisions, publication delay and cost. If a shared log meets the participating teams' needs, it remains a supported deployment.

## 4. The first experiment

The [eleven events](trace.json) are public. A cursor is the last contiguous event a client has applied. The full transition rules are in the [protocol draft](PROTOCOL.md).

| Cursor | What changed | Expected behavior |
|---|---|---|
| 5 | Both initial reviews pass | Use v1 in either scope. A disconnected client must hold. |
| 7 | A client's failed use reproduces | Hold v1 for product codes until independent review. |
| 8 | The reviewer confirms the failure | Block v1 for codes. Continue using it for quantities. |
| 9 | The author proposes v2 for codes | Hold the candidate. |
| 10 | The reviewer checks old samples, the counterexample and another code | Allow v2 for codes. Keep v1 blocked for codes. |
| 11 | The source withdraws the code rule | Block dependent revisions. Quantities remain available. |

The fixture tests decision semantics. The two clients share a machine and the supplied samples are visible. This demonstration provides no estimate of real-world error reduction, independent adoption or network uptime.

## 5. What would convince us?

**Interoperability.** Two independently written clients should agree on the complete set of expected decisions under the same rules. They must also recover after disconnection, handle repeated deliveries and refuse a gap or a conflicting event. A disagreement is a reason to publish a smaller failing case.

**Usefulness.** Start with paired tasks covering code preservation, quoted fields and missing values. An independent contributor keeps a set of new inputs hidden until evaluation. Compare a frozen knowledge base, an updated document containing the same correction, and an agent receiving the structured decision. Hold the model, tool permissions, budget and instructions constant within each comparison. Reset memory and rotate the order of trials.

Count correct completions, wrong deliveries, interventions and unfinished tasks separately. Report repeated attempts of the known error, blocks on unaffected tasks, time to apply a stop online, time to recover after reconnect and reviewer effort. Publish denominators and failures. If fewer errors come from refusing more valid work, revise the policy. If ordinary documentation performs equally well, simplify the pilot.

**Cross-team value.** The first milestone is a case submitted by one team, reproduced by a second and applied by another client. We want to see the decision change in the affected case and remain stable in the control.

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

Our first collaborators can help by contributing a counterexample with an unaffected control, implementing a second client, mapping an existing knowledge format or testing how a replica recovers after a missed correction. A useful contribution can be a few lines of synthetic data and a clear explanation of a mistake.

The repository owner makes initial merge decisions in public pull requests. We credit discovery, reproduction, implementation and review separately. Contributors can challenge a decision with a reproducible case. As participation grows, the project can nominate maintainers by domain and publish the review history behind each appointment.

We will track the work needed to reproduce failures and keep evidence available. That evidence will inform future funding discussions. There is no token sale, allocation, airdrop, paid role or financial entitlement attached to participation.

**Start with [the open issues](https://github.com/yimu67/recheckmesh/issues).** Post the smallest case that could change our minds, or tell us which client you would like to build.
