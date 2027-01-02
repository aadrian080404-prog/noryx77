# 43 — Distributed Experiential and Visual-Cognitive Learning — 2027-01-02

## 1. Purpose

Define a unified learning architecture for NORYX7 in which agents improve through their own authorized actions, analysis, observation, interaction, simulation, games, historical technology evidence and multimodal scene understanding. Learning is distributed across qualified agents and nodes, while verified knowledge is synthesized into a shared, navigable representation.

This extends, rather than replaces:
- `NORYX7_OPERATIONS/05_COGNITIVE_PATTERN_RECOGNITION_AND_EVIDENCE.md` — evidence-governed pattern learning;
- `NORYX7_OPERATIONS/03_POSTIT_INVENTORY_AND_PROGRESSIVE_INTEGRATION.md` — Post-it inventory and progressive integration;
- `architecture/UNIVERSAL_INTELLIGENCE_FABRIC.md` — adaptive cognitive budgets, selective parallelism and agent diversity;
- `architecture/APOLLONIAN_AGENT_PERSONALITY.md` — Eurelian/Pythagorean/Apollonian cognitive strategy diversity;
- `architecture/USER_UNDERSTANDING_FABRIC.md` — consent-bound interaction signals;
- `architecture/COMPLETE_SYSTEM_BLUEPRINT.md` — multimodal adapters and controlled self-improvement.

## 2. Core design decision

NORYX7 learning is not limited to text prediction or static external datasets. Agents learn from structured experience:

`PERCEIVE → REPRESENT → HYPOTHESIZE → PLAN → ACT/SIMULATE → OBSERVE → COMPARE → EXTRACT → VERIFY → SYNTHESIZE → COMMIT`

An experience is a typed, provenance-bound record containing:
- task and execution identity;
- agent identity, role, skill qualification and model/version;
- input observation references and modality;
- context, constraints and initial state;
- hypotheses, plan and predicted outcomes;
- authorized actions and tool/effect records;
- observed outcomes and independent evidence;
- prediction error, uncertainty, confounders and counterexamples;
- reviewer/verifier result and admission state;
- links to the Post-it knowledge atoms and graph nodes derived from it.

The agent's own action log is not automatically ground truth. An action can be unauthorized, incomplete, mistaken, lucky, or have delayed effects. The system must distinguish attempted action, observed effect, independently verified outcome and inferred lesson.

## 3. Three coupled learning loops

### 3.1 Agent experiential learning

Agents improve task strategies by comparing predictions with observed outcomes. The runtime captures successful, failed, partial, interrupted, denied and indeterminate outcomes. Each experience contributes to skill evaluation and candidate policy/model improvement, subject to evidence quality.

For real-world actions, only authorized effects are admissible as operational experience. For risky or irreversible domains, training and experimentation occur in simulation or controlled test environments. No live self-modification of authorization, cryptographic trust, security policy or commit boundaries is permitted.

### 3.2 Shared collective learning

Agents publish compact evidence packages rather than copying all raw context to every peer. A synthesis service deduplicates, resolves references, records contradictions and builds a shared knowledge graph. Nodes retain contributor and verifier provenance. Raw data stays local or access-controlled unless its sharing is explicitly permitted.

A contribution becomes shared knowledge only after provenance, semantic quality, duplication, source dependence and verification checks. Conflicting claims remain represented as competing versions or hypotheses rather than being silently averaged.

### 3.3 Governed model evolution

Learning may produce:
- episodic memory updates;
- semantic graph/Post-it updates;
- procedural skill candidates;
- retrieval/routing improvements;
- model-training examples;
- candidate weight updates or new model versions.

These are different artifacts and require different admission gates. Conversation history, memory and action journals are not automatically training data. A model-weight update requires an admitted dataset snapshot, rights/consent checks, train/validation/holdout isolation, reproducible training, independent evaluation and signed promotion.

## 4. Post-it and node representation

The Post-it is a compact knowledge atom, not a replacement for full evidence. It should be readable by people and machine-operable.

Minimum Post-it fields:
- stable ID, schema/version and concise title;
- one typed claim, procedure, observation, question or hypothesis;
- normalized concepts/entities/relations;
- source and evidence references with content digests;
- time, domain and applicable context;
- status: observed, inferred, simulated, verified, disputed, superseded or rejected;
- confidence/calibration state and known limitations;
- preconditions, expected consequences and failure modes;
- links to parent/child/related/contradicting Post-its;
- contributing agent(s), model versions and independent verifier;
- expiry/revalidation trigger and commit revision.

The graph contains different node classes: entity, concept, event, observation, claim, hypothesis, method, experiment, artifact, agent, model, source, skill and outcome. Edges are typed (supports, contradicts, derived-from, precedes, causes-candidate, uses, implements, tested-by, supersedes, depends-on). Causal edges remain explicitly provisional until causal evidence exists.

Large images, videos, documents and raw datasets remain content-addressed payloads. Graph nodes store references, digests, extracted features and bounded previews, not giant inline payloads. The graph must support traversal at multiple scales: local task view, domain map, cross-domain map and historical timeline.

## 5. Visual-first and multimodal cognition

NORYX7 should not define its foundational representation as letters and code alone. It should support grounded multimodal representations from the beginning: images, spatial layouts, diagrams, documents, audio, video, sequences and actions.

Canonical pipeline:

`RAW MODALITY → PERCEPTION/ENCODER → OBJECTS & FEATURES → SPATIAL/TEMPORAL RELATIONS → SCENE GRAPH → CROSS-MODAL CONCEPTS → LANGUAGE/FORMAL REPRESENTATION → REASONING`

Important properties:
- preserve the original modality reference and provenance;
- extract objects, parts, geometry, layout, text-in-image, motion and temporal ordering where applicable;
- bind words to visual/spatial referents rather than treating language as the only source of meaning;
- retain uncertainty, occlusion, ambiguity and alternative scene interpretations;
- align visual, linguistic, mathematical and action representations;
- allow reasoning to start from an image or scenario without requiring a user to first translate it into prose;
- evaluate on spatial reasoning, object relations, diagram understanding, visual analogy, temporal prediction and grounded action planning.

A visual-first system does not mean discarding language or replacing all internal computation with pictures. It means that language is one representation among several, and that concepts can be grounded in perceptual and relational structures. The model family may combine vision encoders, language models, spatial/action representations and shared latent spaces. The existing `core/multimodal.py` currently defines typed modality references and request digests; it does not itself implement visual encoders, scene graphs or multimodal training.

## 6. Games, logic and chess as training environments

Games and logical challenges are valuable because they provide controlled environments, explicit rules, repeatable states and measurable outcomes.

Training progression:
1. rule and state representation;
2. legal-move/action validation;
3. short-horizon puzzles;
4. tactical and strategic planning;
5. self-play and opponent diversity;
6. explanation and proof of chosen moves;
7. post-game error analysis;
8. transfer tests on genuinely different domains.

Chess can train search, planning, positional evaluation and consequence analysis. Logic games can train constraint satisfaction, deduction and compositional reasoning. Cooperative games can train coordination and communication. These capabilities must be measured independently and not assumed to transfer automatically to engineering, science or real-world judgment. Transfer requires separate evaluation sets and benchmarks.

The current audited architecture has simulation primitives and general cognitive/agent contracts, but the inspected tree did not establish a complete chess/game curriculum, self-play training pipeline or game-to-domain transfer evaluation. These are additions to specify and implement, not capabilities to claim as already operational.

## 7. Learning from the history of technology

Historical technology is a high-value corpus for learning how ideas become working systems and why designs succeed or fail. Build a provenance-bound technology history graph, not a pile of biographies or unverified anecdotes.

Each case study should capture:
- problem and historical context;
- original requirements and constraints;
- contemporaneous primary sources, patents, papers, standards, schematics, prototypes and artifacts;
- design alternatives and rejected approaches;
- materials, components, algorithms and manufacturing constraints;
- test conditions and observed outcomes;
- adoption, maintenance, failure and safety history;
- later reinterpretations, independent corroboration and source disagreements;
- what was knowable at the time versus hindsight;
- reusable principles, limitations and non-transferable assumptions.

Agents can divide work by era, discipline, component, source type and technical question. A synthesis agent creates cross-era timelines and dependency maps. A challenger searches for anachronism, mythologized invention stories, survivorship bias and missing primary evidence. The system may derive candidate principles, but each principle must retain links to the underlying cases and counterexamples.

## 8. Cognitive diversity inspired by divergent human thinking

Use the project's existing Eurelian, Pythagorean and Apollonian profiles as bounded cognitive strategies:
- Eurelian: divergent association, exploration, alternative paths and pattern generation;
- Pythagorean: invariants, formal consistency, mathematical constraints and verification;
- Apollonian: spatial/graph organization, recursive structure, balance and relational composition.

Add complementary roles such as visual-spatial analyst, temporal historian, causal challenger, simulator, procedural learner and synthesizer. Agents can have different bounded search strategies, memory retrieval preferences and explanation modes.

The reference to a highly divergent or twice-exceptional human cognitive style is an engineering inspiration, not a claim that software reproduces a human neurotype or consciousness. Translate the useful functional properties into measurable capabilities: parallel hypothesis generation, cross-domain association, working-memory externalization, visual-spatial reasoning, metacognitive monitoring, rapid strategy switching and independent error checking. Do not encode sensitive user traits into agent profiles or infer them from conversations.

## 9. Resource distribution and node sovereignty

The scheduler allocates tasks by dependency DAG, skill qualification, measured latency, memory/compute availability, energy budget, data locality and policy. It avoids sending the same large context to every agent. Each worker returns compact typed results, evidence references and resource accounting.

Nodes may perform local perception, indexing, feature extraction, simulation, evaluation or training jobs according to hardware capability. Raw private data remains local by default. Shared model updates and graph contributions are signed, versioned and revocable. Offline nodes can continue permitted local learning and reconcile later without assuming that stale or unverified peer state is authoritative.

## 10. Safety, privacy and anti-poisoning

- Separate observed facts, agent claims, simulations, user interpretations and historical hypotheses.
- Never let an agent grade its own output as independent verification.
- Detect duplicate/syndicated sources and correlated agents before counting corroboration.
- Keep train/validation/holdout partitions disjoint by source lineage and time where needed.
- Protect against poisoned examples, reward hacking, self-confirming loops, data leakage and benchmark contamination.
- Do not train on private conversations or user content without explicit, scoped consent and lawful data rights.
- Keep security, authorization and cryptographic trust out of learned model weights; these remain deterministic, independently governed controls.
- Preserve rejected and failed experiences to prevent selective-success memory.
- Use rollback and model/version pinning for every promoted update.

## 11. Implementation and verification sequence

Run the following lanes in parallel, with shared schema and admission gates:

- **E1 Experience capture:** typed action/observation/outcome records and prediction-error accounting.
- **E2 Agent skill learning:** skill-specific evaluation, replay buffers and controlled curriculum.
- **E3 Post-it/knowledge graph:** canonical schemas, graph storage, deduplication, conflict and provenance handling.
- **E4 Visual cognition:** actual vision encoders, scene-graph extraction, spatial/temporal grounding and multimodal evaluation.
- **E5 Games and logic:** chess, logic puzzles, self-play, cooperative games and transfer benchmarks.
- **E6 Technology history:** source ingestion, artifact registry, timelines, technical dependency graphs and counterexample review.
- **E7 Collective scheduler:** DAG-aware load distribution, node locality, resource budgets and bounded result synthesis.
- **E8 Model training/evolution:** admitted datasets, reproducible runs, checkpointing, independent evaluation, signed promotion and rollback.
- **E9 Safety and governance:** consent, data rights, poisoning defense, independent verification, revocation and audit.
- **E10 HYPERSYNTH integration:** cognitive strategy diversity, metacognition, agent coordination and verified knowledge admission.

## 12. Acceptance criteria

A capability is not considered implemented until tests demonstrate:
1. action/outcome records bind to exact task, agent, model, policy and execution identity;
2. failed, denied, partial and indeterminate outcomes are retained distinctly;
3. the same evidence cannot be counted repeatedly through duplicated agents or sources;
4. Post-its preserve provenance, contradictions, supersession and graph integrity;
5. graph queries can reconstruct the supporting evidence chain;
6. visual and spatial tasks can be solved from native visual inputs without mandatory text transcription;
7. game performance is measured on held-out positions and transfer is tested separately;
8. historical claims trace to primary sources and preserve disagreement;
9. workload distribution respects DAG dependencies, node budgets, locality and revocation;
10. no model update can alter security authority or self-promote without independent admission;
11. model training can be reproduced from pinned dataset/config/code versions and produces a signed artifact;
12. privacy, consent, poisoning, rollback, offline and crash-recovery tests pass.

## 13. Current implementation distinction

Existing foundations include the Post-it inventory, bounded multi-agent coordination and routing primitives, Eurelian/Pythagorean/Apollonian personality architecture, evidence-governed pattern-recognition specification, FINCH holdout calibration primitives, multimodal reference envelopes and general simulation primitives.

Not established by the audited tree: end-to-end agent experiential training, a shared semantic Post-it graph that synthesizes all agent experiences, a complete chess/game self-play curriculum, visual encoders and scene-graph learning, a native multimodal foundation-model training pipeline, or validated transfer from game training to other domains.

This document is an architecture extension and implementation plan, not a claim that those missing capabilities are already operational.
