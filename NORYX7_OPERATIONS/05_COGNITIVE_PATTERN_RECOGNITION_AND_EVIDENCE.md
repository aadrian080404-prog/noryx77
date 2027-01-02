# NORYX7 — Native Pattern Recognition, Cognitive Inference and Evidence

- Status: **architecture contract / implementation target; not a claim that the subsystem is implemented**
- Target branch: `integration/postit-inventory-2026-12-02`
- Scope: HYPERSYNTH cognitive kernel; cross-workstream contract for W01–W12 and NORYX7 Matrix
- Governing rule: **a detected pattern is a hypothesis, never an authorization or proof**

## 1. Purpose

Define a native, inspectable pattern-recognition capability that can discover candidate regularities across heterogeneous observations, preserve alternative explanations, test predictions, and update its models only from evidence with known provenance.

The subsystem is not an astrology engine, fortune-teller, chatbot, LLM wrapper, or mechanism for converting symbolic correspondences into facts. Symbolic, historical, cultural, or user-supplied interpretive systems may be represented as explicitly labelled hypothesis families when useful for human-facing analysis. They must never be treated as empirically validated predictive models by default, and must never authorize actions.

The design target is autonomous cognitive infrastructure: local-first, modular, substrate-independent, federated only through explicit trust, and able to operate with bounded resources and intermittent connectivity.

## 2. Cognitive pipeline

Every inference cycle follows this sequence:

1. **Observe** — receive an event, measurement, state transition, report, or agent-produced observation.
2. **Normalize** — convert units and schemas without discarding the original representation.
3. **Provenance-bind** — attach source identity, acquisition method, timestamp, clock quality, integrity digest, consent/scope, and transformation history.
4. **Represent** — encode entities, attributes, relations, temporal intervals, spatial context, and uncertainty in a typed feature representation.
5. **Generate candidates** — detect repetition, co-occurrence, sequence, periodicity, structural similarity, anomalies, and cross-domain correspondences.
6. **Compete hypotheses** — maintain multiple explanations, including a null model and plausible confounders.
7. **Test** — evaluate against held-out observations, counterexamples, shuffled baselines, temporal splits, and where possible prospective predictions.
8. **Calibrate** — compare confidence with observed frequency; mark estimates uncalibrated until adequate independent evidence exists.
9. **Decide eligibility** — emit an inference record with scope, limitations, and expiry. It is an input to decision policy, not an action grant.
10. **Commit** — persist a model update only after evidence validation and durable state commit; record rejected, inconclusive, and superseded hypotheses too.

No stage may silently collapse uncertainty into certainty. Missing evidence is not positive evidence.

## 3. Pattern classes and representation

The candidate detector may operate over several complementary families:

- **Structural:** graph motifs, repeated topology, role symmetry, dependency shape, and invariant relations.
- **Temporal:** recurrence, phase shifts, event ordering, duration distributions, change points, and periodicity.
- **Spatial:** proximity, trajectories, topology, neighborhood changes, and spatial-temporal coupling.
- **Statistical:** distributions, correlations, conditional dependence, outliers, drift, and regime changes.
- **Causal candidates:** intervention-sensitive relations and directed hypotheses. Correlation alone never upgrades a relation to causal.
- **Semantic / symbolic:** named concepts, metaphors, archetypes, historical correspondences, and human-provided interpretations. These remain a separately typed evidence class.
- **Adversarial:** deliberately planted repetition, poisoned observations, spoofed timestamps, coordinated sources, and patterns that disappear under independent sampling.

Each candidate is a typed record, not a free-form conclusion. Minimum fields:

- candidate ID and model version;
- pattern family and feature-space version;
- exact source observation IDs and provenance digests;
- time window and operating domain;
- candidate relation and expected recurrence conditions;
- baseline/null comparison;
- alternative hypotheses and known confounders;
- training/validation/holdout partition identifiers;
- observed effect size and uncertainty interval, when estimable;
- calibration status and sample adequacy;
- counterexamples, failed tests, and expiry condition;
- authoring agent and independent verifier evidence.

## 4. Reliability and anti-self-deception controls

The cognitive kernel must resist the common failure modes of pattern recognition:

- **Apophenia / multiple comparisons:** control search breadth, correct for repeated testing where appropriate, and require out-of-sample confirmation.
- **Confirmation bias:** preserve disconfirming observations and require a competing-hypothesis set.
- **Selection and survivorship bias:** record how observations entered the sample and what was not observed.
- **Temporal leakage:** split by time or event lineage; do not allow future information into past predictions.
- **Source dependence:** identify duplicated, copied, syndicated, or mutually dependent observations before calling them independent.
- **Base-rate neglect:** compare predictions with a suitable baseline and report absolute as well as relative performance.
- **Drift:** expire or revalidate patterns when the environment, source, population, or generating process changes.
- **Adversarial manipulation:** test whether small input changes, source collusion, or poisoned examples can manufacture a high-confidence pattern.
- **Narrative overfit:** prohibit post-hoc explanations from being scored as successful forecasts unless the prediction was recorded before the outcome.

A candidate may be useful for exploration while remaining unsuitable for operational decisions. The system must expose this distinction.

## 5. Symbolic systems and divination-like claims

Astrology, tarot, numerology, omens, and other symbolic systems can be modelled as cultural or interpretive frameworks, not silently promoted to predictive truth.

If such a framework is evaluated, the protocol must:

1. define its claims in advance in observable terms;
2. timestamp predictions before outcomes are known;
3. specify the population, time horizon, and success criteria;
4. compare results with base rates and blinded/randomized baselines;
5. prevent reinterpretation of failed predictions after the fact;
6. publish the full denominator, including misses and ambiguous cases;
7. replicate on independent data.

A person's intuitive pattern recognition is also not self-validating. It can generate valuable candidate hypotheses, but reliability is established through prospective records, calibration, and repeatable results. Human intuition and external consultation are inputs to be evaluated, not privileged authorities.

## 6. HYPERSYNTH and agent composition

The cognitive kernel exposes bounded operations rather than unrestricted agent discretion:

- Observation agents extract typed features and preserve source provenance.
- Structural agents propose candidate motifs and invariants.
- Temporal agents detect cycles, sequence changes, and regime shifts.
- Adversarial agents search for confounders, spoofing, leakage, and counterexamples.
- Verification agents independently test pre-registered predictions and holdout performance.
- Synthesis agents reconcile results without erasing disagreement or uncertainty.

Agent composition is task-specific and capability-gated. Each agent has a declared role, version, skill qualification, identity, resource budget, and evidence history. A specialist cannot approve its own qualification or independently verify its own output.

The HYPERSYNTH supervisor retains authority over task decomposition and admission, but no cognitive score, consensus count, or pattern confidence can bypass ActionGate, principal authorization, Recovery fencing, provider reconciliation, or commit rules.

## 7. Cross-workstream contracts

| Workstream | Pattern-recognition dependency / contribution |
|---|---|
| W01 — Identity and authority | Bind observations and agent outputs to authenticated principals and enrolled keys; labels are not identities. |
| W02 — Canonical worker | Carry immutable observation, task, model, and evidence digests through the canonical worker envelope. |
| W03 — State and memory | Store versioned observations and model updates; update long-term memory only after durable commit. |
| W04 — Recovery and scheduling | Fence stale inference jobs, bound concurrent analysis, and preserve deterministic replay inputs. |
| W05 — Provider effects | Treat external data retrieval and side effects as idempotent, attributable operations; unknown effects remain indeterminate. |
| W06 — Independent verification | Validate predictions and model claims with a verifier separated from the proposing agent and training data. |
| W07 — FINCH | Use calibrated, holdout-tested risk signals; heuristic scores remain labelled uncalibrated until evidence qualifies them. |
| W08 — Egress | Apply least-privilege, expiring network access to data acquisition; inference does not grant network access. |
| W09 — Keys | Protect sensitive observations and model artifacts with external key authority, rotation, revocation, and recovery. |
| W10 — Qualification | Require independently reviewed skill qualification for agents that create or verify high-impact inference. |
| W11 — Federation | Exchange signed, versioned evidence summaries under explicit membership and provenance rules; quorum is not truth. |
| W12 — Financial integrity | Never convert inferred intent, correlation, or a forecast directly into a financial instruction; preserve ledger and reconciliation boundaries. |

## 8. Multiscale, fractal, fluid and compressed-state concepts

These concepts are admissible as engineering techniques only when translated into explicit mathematics and testable invariants:

- **Multiscale / fractal analysis:** compare structures at different resolutions; test whether apparent self-similarity survives sampling and scale changes.
- **Fluid-dynamic models:** use flow, pressure, turbulence, or transport analogies only where a defined state space, conservation rule, and measurable mapping exist.
- **Compressed states:** preserve a reversible or explicitly lossy encoding contract, source digest, version, and reconstruction error bound. Compression must not erase provenance or uncertainty.
- **Parallel / mirror worlds:** isolate counterfactual simulations, decoy environments, and adversarial sandboxes from production state and real credentials. A simulated outcome is never recorded as a real-world observation.
- **Pythagorean / Eurelian personality motifs:** may guide the naming or organization of cognitive modes, but cannot substitute for capability definitions, measurable behavior, or safety constraints.

These are candidate modelling tools, not evidence that the system has extraordinary predictive powers.

## 9. Device sovereignty and Matrix placement

Pattern extraction should run as close as practical to the authorized source device. Raw personal observations remain local by default. A node may publish only an explicitly authorized, minimized, integrity-bound evidence summary. Participation is voluntary and revocable; revocation stops future processing and sharing according to the node's retention contract.

Offline operation must remain useful: local models, bounded queues, deterministic replay, and deferred federation. Connectivity is an explicit capability with a time-bounded lease, not an ambient assumption. No central node is implicitly trusted to define truth for all other nodes.

## 10. Decision and action boundary

The output of this subsystem is an **Inference Evidence Package**, containing candidate patterns, competing explanations, provenance, tests, calibration state, uncertainty, and expiry.

It may inform a later planner. It cannot itself:
- authorize an agent, device, user, or principal;
- grant capabilities or network access;
- trigger a provider effect or financial transaction;
- override human consent or policy;
- declare a simulated or symbolic event to be real;
- write verified memory before the commit boundary.

The action path remains: intent → authorized plan → ActionGate → canonical worker → provider effect (if any) → independent verification → durable state commit → memory update.

## 11. Acceptance gates

The subsystem is not implementation-complete until all of the following are demonstrated:

1. Identical replay inputs produce reproducible candidate records under a pinned model/runtime version.
2. Every candidate can be traced to source observations and transformations.
3. Null models, alternative explanations, and disconfirming evidence are retained.
4. Prospective holdout evaluation prevents post-hoc prediction rewriting.
5. Calibration is measured on independent data; insufficient data yields **uncalibrated**, not a fabricated probability.
6. Poisoning, source duplication, temporal leakage, and adversarial pattern injection tests fail safely.
7. A verifier independent of the proposer can reject a candidate without the proposer rewriting the evidence.
8. Stale identity, qualification, model, or Recovery epochs block admission.
9. No candidate score can cross the authorization or external-effect boundary.
10. Offline restart, crash recovery, revocation, and memory-commit ordering are tested.
11. Local data minimization and consent/revocation behavior are demonstrated on device nodes.
12. All claims distinguish implemented behavior, test evidence, simulation, and future design.

## 12. Implementation sequence

Run these lanes concurrently, but integrate only through explicit contracts:

- **Lane A — data and provenance:** typed observation schema, canonical digests, lineage, clock quality, and local retention.
- **Lane B — candidate engine:** structural, temporal, statistical, and anomaly detectors with bounded compute.
- **Lane C — hypothesis testing:** null models, competing hypotheses, holdout partitioning, prospective prediction ledger, and calibration.
- **Lane D — adversarial evaluation:** poisoning, leakage, collusion, duplicate sources, and counterexample generation.
- **Lane E — HYPERSYNTH integration:** typed Inference Evidence Package, specialist qualification, independent verification, and planner admission.
- **Lane F — Matrix/runtime:** offline execution, resource budgets, signed evidence summaries, revocation, and secure state/memory commit.

A lane is complete only when its acceptance evidence is attached to the exact code/model version. Documentation, simulations, and unit tests must not be presented as production deployment or real-world predictive validation.
