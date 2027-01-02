# 41 — NORYX7 Conversational Cognitive Interface: OpenAI Benchmark and Integration Blueprint — 2027-01-02

## Scope and evidence

Source audit: commit 2d0eef38c71238131bf4311470fd7b151c4064cf, PR #213, base 7d900bc75843ea968aa5886d251dbfac83a5d93c. PR remains open/draft/unmerged. The frozen baseline and main remain untouched.

This report combines official OpenAI engineering references with direct source inspection. It is an architecture blueprint, not a claim that the proposed interface is already implemented.

## Executive decision

NORYX7 should build a first-class Conversational Cognitive Interface (CCI): a ChatGPT-class interaction surface over the existing NORYX7/HYPERSYNTH runtime. It must not become a chatbot that owns system authority.

The separation is:
- Model: interprets language, reasons, proposes plans and structured tool calls.
- CCI: owns conversation/session UX, streaming, multimodal ingress/egress, context assembly and response rendering.
- HYPERSYNTH: owns decomposition, planning, agent orchestration, verification and stop conditions.
- NORYX7 trust boundary: identity, policy, DefenseGate, ActionGate, recovery, leases, provider execution, recipient fencing, independent proof and durable journal own all real effects.
- Memory: conversation history, semantic memory and operational state are distinct stores with different authority and retention rules.

The user experience can be as rich as ChatGPT without making the model or the UI the security authority.

## Official OpenAI engineering sources examined

1. A Practical Guide to Building AI Agents (15 Jan 2026)
https://openai.com/business/guides-and-resources/a-practical-guide-to-building-ai-agents/

Lessons: agent = model + tools + explicit instructions/guardrails; tools should be standardized and separated into data, action and orchestration categories; establish a strong-model baseline and evaluate before cost/latency optimization; start with a single orchestrator and split into specialists only when justified; bound retries, define exit conditions and hand back to humans for high-risk actions; guardrails supplement authentication and authorization, never replace them.

2. How OpenAI built Intelligent UI in ChatGPT (18 Dec 2026)
https://openai.com/index/how-we-built-intelligent-ui/

Lessons: Markdown alone limits useful interaction; arbitrary HTML/JS is expressive but costly and awkward on mobile; prebuilt cards are efficient but rigid. A constrained component format, compiler, client runtime and native renderers provide a better balance. Model-authored UI code is sandboxed, has limited APIs, preserves state during streaming, and is red-teamed for exfiltration and privilege escalation. OpenAI also measured and optimized the performance overhead of the compiler/runtime/renderer.

3. InstructGPT / RLHF
Overview: https://openai.com/index/instruction-following/
Original paper: https://cdn.openai.com/papers/Training_language_models_to_follow_instructions_with_human_feedback.pdf

Lessons: supervised demonstrations, human preference comparisons and reward-model optimization can improve instruction following. Preference alignment is not factual proof, universal safety or broad societal alignment. Held-out evaluation and regression testing matter. Safety depends on deployment architecture as well as model training. NORYX7 should first build evaluation data and feedback operations; do not start by training a frontier foundation model from scratch.

4. OpenAI Platform / Responses API
https://platform.openai.com/overview
Migration reference: https://platform.openai.com/playground?assistant=asst_MLZgVy7CSjBGoFkwY9RmX9os&mode=assistant

The current platform direction surfaced in the documentation is Responses API for new integrations; the Assistants API sunset is documented as 26 August 2026. Treat Responses as one provider adapter target. Validate exact API features, event schemas, retention, region, supported modalities, limits and pricing at implementation time.

## NORYX7 source baseline

### Existing foundations
- noryx7_runtime/model_fabric.py: provider-neutral adapter protocol, capability routing, cost/latency ranking, bounded fan-out, request digests, result envelopes and optional HMAC binding.
- core/llm/agent.py: LLMBackedAgent, task/system prompt assembly and output verification. It explicitly leaves authorization, tool dispatch, verification and state with NORYX7.
- core/llm/model_fabric_bridge.py: bridge from LLMBackedAgent to ModelFabric.
- core/operational_runtime.py: primary/secondary agents, operational fabric, HYPERSYNTH integration, encrypted memory/state journal requirements and security posture reporting.
- core/operational_fabric.py: agent selection and skill qualification snapshots/revalidation.
- core/hypersynth_runtime.py: ActionGate, tool executor, collaboration, authenticated principal propagation and task execution.
- core/interaction_context.py: bounded user-understanding context; raw content retention is prohibited in that object.
- gateway/server.py: HTTP gateway, authenticated session flow and proof-bound principal path.
- core/secure_memory.py, core/memory.py and core/memory_hierarchy.py: memory primitives to map into explicit conversation-memory contracts.

### Gaps confirmed in source
1. noryx7_real_chat.py is a terminal demonstration. It creates a new execution ID/bridge per input, declares tools disabled and LLM authority none. It is not the complete gateway/runtime conversation path.
2. ModelFabricBridge.generate() requires text, prefers reasoning/chat, uses min_models=1, max_models=1 and tools=(). It is a safe generation-only bridge, not yet a typed tool-calling or multimodal interface.
3. ModelAdapter.generate() returns a generic value. The inspected path lacks a complete provider-neutral typed protocol for streamed response events, structured tool calls, multimodal payloads, usage/cost metadata, refusal states, continuation cursors and provider response IDs.
4. The inspected gateway exposes text execution, not a full durable conversation API with history, streaming, cancellation, attachments, approval requests and multimodal input/output.
5. OperationalNORYXRuntime still reports DefenseGate not configured/enforced and state-memory atomic commit false. The conversational interface must not conceal these gaps.
6. Primary/secondary agent collaboration is not automatically independent consensus. Correlated outputs or the same model/provider must not be presented as independent corroboration.

## Proposed CCI architecture

Client surfaces: Android / iOS / Web / Desktop / local node
→ Conversation Gateway: proof-bound principal/tenant, conversation and turn IDs, idempotency, rate limits, streaming, cancellation, attachments
→ CCI Orchestrator: intent/mode classification, context assembly, retrieval, response format selection, run state machine
→ Memory & Knowledge Plane: ephemeral context, episodic history, approved semantic memory, provenance-backed retrieval; operational state remains separate
→ HYPERSYNTH: decomposition, planning, simulation, agent routing, verification and bounded retries
→ Model Fabric: OpenAI Responses adapter, other hosted providers, local/edge models, capability/cost/latency/privacy routing
→ Tool Catalog: data tools, action proposals, orchestration tools, visualization tools
→ NORYX7 trusted execution: identity → policy → DefenseGate → ActionGate → lease/recovery → provider → recipient atomic fencing → independent proof → PCTF/journal commit → memory projection after commit
→ Typed response stream: text, citations, structured data, progress, approvals, images/audio/video/documents, safe UI tree
→ Response compiler + sandboxed client runtime + native renderers.

CCI is a presentation and cognitive coordination layer, not a second privileged execution path.

## Required subsystems

### 1. Conversation protocol (new)
Define durable Conversation, Turn, Run, MessageItem and Event contracts. Bind each to tenant/principal, policy revision, retention class, timestamps and correlation IDs. Support typed text/media/tool/citation/refusal/UI items, monotonic event sequences, idempotency, reconnect/resume, cancellation, export, deletion and portability. Conversation history is contextual data, never the authoritative action journal.

### 2. Model Fabric v2
Extend existing routing with typed request/response contracts:
- Request: message items, policy references, context references, required/preferred modalities, output schema, tool manifests, privacy/region constraints, budget and correlation IDs.
- Response: typed content blocks, structured tool-call proposals, refusal/finish state, model/provider/version, usage, latency, cost, response ID, streaming cursor and provenance.
- Normalized streaming events: started, text delta, structured item, tool proposal, tool result, completed, failed and cancelled.
- Strict schema validation; malformed, extra-field or ambiguous proposals rejected.
- Model capability never equals NORYX7 execution authority.
- Routing must account for privacy classification, region, modality, quality, latency, cost and availability.
- Preserve one-model baseline; fan-out only when evals show value. Uncalibrated model self-confidence is not proof.

Implement OpenAI Responses as one adapter behind ModelFabric. Keep vendor-specific event names and IDs inside that adapter. Add at least one independent provider and a local/edge adapter for portability and continuity.

### 3. Tool manifest and execution
Version every tool with ID, input/output schema, category, capability/resource scope, effect class, data classification, residency, timeout/retry/idempotency policy, approval requirements, evidence requirements, owner, provenance and revocation state.

Execution flow:
1. Model emits a typed proposal, not an executable authority token.
2. CCI validates schema, intent and context.
3. HYPERSYNTH creates canonical task/plan step.
4. Trusted registries resolve principal, resource and capability; caller/model metadata is not authoritative.
5. Data/read tools follow scoped read policy.
6. Effectful tools pass DefenseGate, ActionGate, user approval when required, durable lease and provider ledger.
7. Recipient atomically enforces fencing with the effect.
8. Independent receipt/verifier and PCTF/journal determine outcome.
9. Only verified outcomes are presented as completed or projected into authoritative memory.

Never infer that an action succeeded from the model's prose. An indeterminate result must remain indeterminate and unsafe replay must be blocked.

### 4. Context, retrieval and memory
Keep four separate layers:
A. Turn context: current request and temporary working state.
B. Episodic conversation memory: selected history/summaries with source references and retention.
C. Semantic memory: durable user/project facts only after policy-approved extraction, provenance, scope, expiry, conflict handling and consent where required.
D. Operational state: approvals, leases, provider effects, security posture, committed transitions and journals. This is not vector memory and cannot be overwritten by a model summary.

Retrieval needs tenant/principal isolation, hybrid search, version/timestamp/source reliability, citations, context budgets and prompt-injection isolation. Retrieved pages, files and tool outputs are untrusted data. Summaries must retain links to original evidence. Corrections/deletions must propagate to indexes, caches and derived summaries.

### 5. Agent orchestration
Start with one primary user-facing orchestrator. Specialists are qualified tools/subroutines selected by domain. The secondary agent is a challenger/reviewer returning structured critique and evidence, not an automatic second vote. An independent verifier checks claims and effects against deterministic contracts and external evidence. Use decentralized handoff only when the specialist genuinely needs to own the interaction.

Each handoff carries immutable references to principal, turn, execution, task scope, budget, deadline, data classification, grants and trace. Qualification does not grant authorization.

### 6. ChatGPT-class response/UI stack
Build a constrained NORYX Response Format, not unrestricted HTML or arbitrary model-generated JavaScript.

Initial primitives: text, title, caption, list, table, citations, images/audio/video/documents, charts, maps, timelines, diffs, diagrams, comparison panels, progress states, approval prompts and explicit input controls.

Pipeline:
1. Model emits a constrained component tree.
2. Server parser/compiler validates schema, allowlist, bindings and resource limits.
3. Compiler emits platform-neutral render tree and safe interaction declarations.
4. Sandboxed client runtime handles local UI state.
5. Native Android/iOS/Web/Desktop renderers implement platform-native controls.
6. Every UI action calls the gateway; UI code cannot directly mutate operational state or invoke providers.

Security: no unrestricted network/filesystem/secrets/process/reflection/dynamic imports; no arbitrary HTML/JS in default path; allowlisted bindings; server-side authorization; strict depth/size/time limits; isolation/CSP; no cross-conversation state; stable component identity during streaming; accessibility/localization/offline fallback. Red-team for exfiltration, cross-tenant access, prompt injection, UI spoofing and privilege escalation.

### 7. Multimodal
Stage image/document input first (malware scanning, OCR/layout parsing, provenance, citations), then audio (streaming speech, turn-taking, speaker/session binding and recording policy), then video (bounded frame sampling, timestamps and synchronization). Spatial output includes diagrams, charts, maps and timelines. Sensor/device input is a typed observation, never a trusted command. Every modality has limits, classification, retention and deletion behavior.

### 8. Evaluation, alignment and safety
Create an NORYX Conversational Evaluation Suite before fine-tuning:
- instruction following and intent preservation;
- multi-turn consistency and context recall;
- factuality, grounding and citation correctness;
- uncertainty/refusal calibration;
- tool choice, argument correctness and schema compliance;
- authorization bypass and prompt-injection resistance;
- memory contamination, tenant isolation and deletion propagation;
- multimodal grounding;
- latency, throughput, cost and graceful degradation;
- crash/reconnect/cancellation/indeterminate action behavior;
- user preference and accessibility.

Use expert golden tasks, consented/PII-minimized user tasks, adversarial corpora, hard negatives, held-out users/domains/providers and disagreement sets. Separate deterministic pass/fail gates from human preference scores. Pin model, prompt, tool and schema versions; canary and rollback. RLHF/DPO/fine-tuning only after data rights, consent, labeler rubric, reviewer agreement, provenance, held-out evals and regression controls exist.

## Mapping to W01–W12

| Segment | CCI requirement |
|---|---|
| W01 Identity | Bind every conversation, message, attachment and tool request to authenticated principal/tenant; revocation terminates protected sessions. |
| W02 ActionGate | Tool calls are proposals; canonical HYPERSYNTH task and ActionGate own authorization. |
| W03 Recovery | Stable execution ID, deadline, cancellation and lease/recovery binding for every effectful run. |
| W04 Recipient fencing | Production effect adapters prove atomic recipient-side fencing; otherwise disable effects. |
| W05 Defense | Mandatory DefenseGate and trusted zone/asset resolution before protected cross-zone access. |
| W06 PCTF | Intent/receipt/proof, signature/authority/revocation/journal checks for effectful operations. |
| W07 Provider | Model and action providers are separate trust domains; model adapter has no action authority. |
| W08 Memory | Conversation history, semantic memory and operational journal are separate, encrypted and lifecycle-managed. |
| W09 Agents | Specialist qualification, identity, revocation and task-scoped context. |
| W10 Federation | Tenant routing, membership epochs, signed handoffs and partition-safe conversation semantics. |
| W11 Egress/offline | Data residency-aware model routing, local/edge fallback and tested reconnect/replay. |
| W12 Deployment | Streaming load, concurrency, storage, inference cost, p95/p99 latency, failover and independent audit. |

## Recommended implementation sequence

Phase A — Conversation contract: Conversation/Turn/Run/MessageItem/Event schemas; durable store, tenant/principal binding, idempotency; typed ModelFabric response and streaming; OpenAI Responses adapter without core vendor lock-in.

Phase B — Context and memory: token-budgeted context assembler; separate episodic/semantic/operational memory; provenance retrieval and prompt-injection isolation; memory update transaction and deletion propagation.

Phase C — Tools: versioned Tool Manifest; data-only tools first; read-only research/file/document tools with citations; effectful tools only after DefenseGate, leases and recipient fencing are mandatory in the canonical path.

Phase D — UI and modalities: constrained response tree/compiler, sandboxed web runtime, native mobile renderers, progressive streaming and stable UI state; image/document first, audio next, video after independent evals.

Phase E — Quality and scale: qualified specialists, independent verifier, human escalation, evals/red-team, canary/rollback, model routing, multi-node/federated continuity.

## 16-week operational target and release gates

A credible 16-week objective is a production-oriented conversational interface for a bounded, named deployment scope: real multi-turn continuity, text and document/image input, structured outputs, safe read-only tools, qualified agent orchestration, evidence-backed action proposals, and protected action execution only where every runtime gate is implemented.

Do not equate millions of stored conversation records with millions of requests, accounts, protected endpoints, proof-enrolled devices or external recipients enforcing fencing. These are separate scale and assurance claims.

Release gates: exact-SHA CI; authenticated end-to-end conversation/tool integration; tenant isolation; streaming resume/cancel; retrieval provenance and injection resistance; provider outage/failover; action crash windows and recipient fencing; memory commit/deletion correctness; p50/p95/p99 latency, throughput and cost; independent security review and deployment evidence.

For safety-critical/industrial systems, keep the conversational interface advisory/read-only unless certified safety systems, independent interlocks and authorized operator controls separately approve actuation.

## Decisions to preserve

1. NORYX7 remains provider-neutral.
2. HYPERSYNTH remains the cognitive execution kernel; CCI is the conversational access surface.
3. Models reason and propose; they cannot grant themselves authority.
4. Data retrieval, action execution and agent orchestration remain distinct.
5. Human approval is required for sensitive, irreversible and high-impact actions according to policy.
6. Conversation memory cannot override signed operational records or policy.
7. No model-authored code executes with host privileges.
8. Every model/tool/agent call is traceable, bounded, attributable and replay-safe.
9. Local/edge operation and revocable federation remain first-class constraints.
10. OpenAI Responses/Agents/Intelligent UI are reference designs; NORYX7 owns its contracts, governance, runtime and trust boundary.

## Final assessment

NORYX7 does not need to recreate the foundation-model training stack that produced GPT. It needs to integrate strong existing models behind a richer typed provider-neutral interface and build the missing systems around them: durable conversations, memory/retrieval, streaming, structured tool proposals, multimodal I/O, safe dynamic UI, evaluation and production operations.

The highest-value immediate change is not enabling arbitrary tools on the current chat script. It is introducing a typed conversation/run protocol and richer ModelFabric adapter contract, then connecting that protocol to HYPERSYNTH. This preserves NORYX7's security separation while establishing the foundation for a ChatGPT-class NORYX7 experience.
