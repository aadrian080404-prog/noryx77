# 42 — Native NORYX Browser, Autonomous Model Lifecycle and Training-Spec Audit — 2027-01-02

## Scope and evidence

Audited PR #213 at exact HEAD `40095b0d174e0f4318153d673065358894b19b54`, including the repository tree and the source-of-truth architecture, cognitive-pattern, browser and CCI documents. This is a documentation/source audit, not a claim that a native foundation-model training system or browser-hosted cognitive runtime is implemented.

## Governing product correction

NORYX7 must be operationally self-contained. No external model API, hosted AI provider, third-party cloud, external orchestration service, or vendor-controlled runtime may be a required dependency for core cognition, training, memory, security, or execution.

NORYX Browser is a first-party NORYX7 surface and controlled operating environment through which native NORYX7 capabilities are exposed. It is not a thin UI for an external model. The browser may host or securely connect to first-party local services and device/edge nodes through explicit native contracts. Heavy training may be distributed across NORYX7-owned/authorized compute nodes; this does not imply that a phone browser alone can pretrain a frontier-scale model.

External interoperability may exist as an optional, explicitly authorized adapter. It must not be a boot dependency, authority root, required model source, or single point of failure.

## Important repository contract discrepancy

The current `noryx-browser/README.md` and `architecture/COMPLETE_SYSTEM_BLUEPRINT.md` define Browser v0.1 as a standalone Android WebView with no AI/HYPERSYNTH, and say future integration occurs through explicit adapters. This is a valid description of the current v0.1 security baseline, but it does not yet express the expanded product target clarified for the integrated NORYX7 Browser.

Do not silently rewrite the historical v0.1 contract or weaken its security baseline. Add a versioned native integration contract that preserves the isolated browser shell while introducing a first-party NORYX runtime bridge, local service discovery, authenticated device identity, capability-scoped IPC, content/attachment handoff, streaming UI events, cancellation, offline behavior and revocation. No unrestricted JavaScript bridge or ambient browser authority.

## What the existing training/learning specifications actually cover

### A. Native cognitive-pattern learning — specified at architecture level

`NORYX7_OPERATIONS/05_COGNITIVE_PATTERN_RECOGNITION_AND_EVIDENCE.md` defines a substantial evidence-governed learning protocol:

1. Observe and normalize inputs without discarding originals.
2. Bind provenance, source identity, acquisition method, clock quality, integrity, consent/scope and transformation history.
3. Represent typed features, entities, temporal/spatial relations and uncertainty.
4. Generate structural, temporal, spatial, statistical, causal-candidate, semantic and adversarial pattern candidates.
5. Maintain competing hypotheses, null models, confounders and counterexamples.
6. Test against held-out observations, shuffled baselines, temporal splits and prospective predictions.
7. Calibrate only against observed frequencies and independent evidence.
8. Admit inference records with scope, limitations and expiry.
9. Persist model updates only after evidence validation and durable commit; retain rejected, inconclusive and superseded hypotheses.

It specifies training/validation/holdout partition identifiers, leakage and poisoning controls, independent verification, source-dependence analysis, drift expiry and six parallel implementation lanes (data/provenance, candidate engine, hypothesis testing, adversarial evaluation, HYPERSYNTH integration, Matrix/runtime).

This is a genuine specification for training and updating NORYX7's pattern-recognition/inference models. It is not, by itself, a full recipe for pretraining a general-purpose language foundation model.

### B. Controlled self-improvement — specified as a governance invariant

`architecture/COMPLETE_SYSTEM_BLUEPRINT.md` specifies:

`ANALYZE → PROPOSE → SIMULATE → TEST → VERIFY → EXTERNAL ADMISSION`

Model output cannot self-admit trusted architectural, security or policy changes. This defines the admission boundary, not the optimizer, dataset, loss function or model-training implementation.

### C. Cognitive and interaction learning — bounded specifications

`architecture/USER_UNDERSTANDING_FABRIC.md` specifies consent-bound extraction of non-sensitive interaction signals, provenance, confidence, deterministic bounds and correction by explicit user feedback. It is a personalization/profile-learning process, not foundation-model weight training.

`architecture/UNIVERSAL_INTELLIGENCE_FABRIC.md` and `architecture/AI_SYSTEMS_PARITY.md` define cognitive budgets, retrieval, model routing, agent collaboration, multimodality, evaluation and safety as capability requirements. They do not specify a complete native neural training pipeline.

## Missing foundation-model training specification

The audited files do not yet define a complete, implementation-ready native language/multimodal model training recipe. The following must be made explicit before claiming that NORYX7 can train its own general-purpose model:

- model families and versioned architecture configurations (MICRO/SMALL/MEDIUM/LARGE/FRONTIER), parameter budgets and modality boundaries;
- tokenizer design, vocabulary, special tokens, training corpus and compatibility/versioning;
- corpus acquisition, consent/licensing, provenance, data classification, deduplication, quality filters, poisoning detection and retention;
- pretraining objective(s), sequence packing, context lengths, data-mixture policy and sampling;
- optimizer, learning-rate schedule, batch/gradient accumulation, precision, parallelism and reproducibility seeds;
- checkpoint format, atomic checkpointing, resume semantics, artifact signing and rollback;
- compute scheduler, hardware discovery, memory/thermal/power budgets, distributed training and node-failure recovery;
- continued pretraining, supervised fine-tuning, preference optimization and verifiable-reward stages, each with explicit eligibility and stop gates;
- tool-use and structured-output datasets, refusal/safety data, multimodal alignment and grounding;
- train/validation/test isolation, contamination detection, benchmark suite, confidence intervals, calibration, regression and independent evaluation;
- distillation, quantization, packaging, local inference, model registry, staged rollout and revocation;
- data/model lineage linking every released weight artifact to source snapshots, training config, code commit, run, evaluation and approval.

The model lifecycle must be native and reproducible. Third-party frameworks or libraries may be vendored, audited and pinned as implementation components if desired, but runtime training/inference must not require their hosted services or remote model hubs.

## Native NORYX7 learning and model lifecycle target

Separate three learning loops; do not collapse them into one vague "self-training" mechanism:

1. **Foundation/model learning:** corpus → tokenizer → pretraining/continued pretraining → instruction and task fine-tuning → preference/verifiable-reward alignment → multimodal specialization → evaluation → signed model artifact.
2. **Cognitive/domain learning:** observations → provenance-bound features → competing hypotheses → holdout/prospective tests → calibration → independently verified model update → durable commit.
3. **Operational/adaptive learning:** runtime outcomes, user corrections and failure analysis → candidate improvement → isolated simulation → regression/security/evaluation gates → signed approval → staged rollout; no live self-modification of trust boundaries.

Training data, conversation history, semantic memory, inference evidence and operational journals are distinct data classes with separate permissions. Conversation text must never automatically become training data. Training examples require explicit provenance, rights/consent policy, privacy filtering and dataset admission.

## Native Browser integration target

The browser is the first-party user-facing access point, not the model itself. The target composition is:

`NORYX Browser UI ↔ authenticated local NORYX service ↔ CCI/session runtime ↔ HYPERSYNTH ↔ native Model Fabric ↔ local/edge training and inference resources`

- Browser owns navigation, rendering and user interaction; it does not own security authority.
- Local NORYX service owns authenticated sessions, conversation/run state, attachment intake, streaming, cancellation and offline queues.
- HYPERSYNTH owns task decomposition, model/agent orchestration, evaluation and stop conditions.
- Native Model Fabric selects only NORYX-controlled model artifacts and authorized local/edge resources for core operation.
- Training control plane manages datasets, jobs, checkpoints, evaluations and model promotion under signed policy.
- ActionGate/Defense/Recovery/recipient fencing remain the only path for real effects.
- Browser-originated content and web pages are untrusted input; prompt injection cannot alter policy, model weights, training data admission or tool authority.

## Parallel work lanes

- **Lane A — Browser/runtime contract:** versioned native bridge, local service identity, capability-scoped IPC, streaming, cancellation, offline/revocation tests.
- **Lane B — model registry and inference:** native model artifact format, manifests, capability metadata, local inference adapter, deterministic loading and rollback.
- **Lane C — training data plane:** provenance-bound corpus manifest, data cleaning/deduplication, privacy/licensing gates, tokenizer artifacts and immutable dataset snapshots.
- **Lane D — training engine:** reproducible config, pretraining/SFT/preference loops, checkpoint/resume, hardware scheduler and resource telemetry.
- **Lane E — cognitive learning:** implement the existing pattern-recognition contract with holdout/prospective evaluation and independent verification.
- **Lane F — evaluation and safety:** fixed benchmark suites, contamination checks, adversarial poisoning, prompt injection, calibration, regression and release gates.
- **Lane G — security and governance:** signed datasets/weights/configs, reviewer separation, admission, revocation, rollback and audit.
- **Lane H — multimodal and tool-use:** add modalities incrementally with typed schemas, provenance and separate effect authorization.

All lanes proceed in parallel, but artifacts are admitted only through explicit dependency and verification gates.

## Acceptance rule

NORYX7 may claim native self-training only when it can demonstrate, on a pinned NORYX-owned execution environment, a reproducible training run from an admitted dataset snapshot through checkpoint, evaluation, signed artifact promotion and local inference, with restart/revocation/rollback tests. A pattern detector learning from evidence, a memory update, a fine-tuning script, or a successful browser build alone does not satisfy this gate.

## Current exact-head CI

At HEAD `40095b0d174e0f4318153d673065358894b19b54`, all six returned PR workflows were completed with conclusion `success`: Runner Smoke, JARVIS Polyglot Verification, Source Secrecy, Core Verification, NORYX7 tests and Foundation Verification. This validates the CI workflows for that exact SHA; it does not establish native model-training or production deployment capability.

## Repository safety

All work remains on PR #213 integration branch. Do not modify `main` or the frozen architecture baseline. This report records a specification gap and a versioned integration target; it does not claim runtime implementation.
