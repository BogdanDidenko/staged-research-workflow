---
name: staged-research-workflow
description: "Run a research project as a graph of reviewed stages in the QAOS pattern (Dulal et al., arXiv 2610.05304): problem formalization before the literature review, then evidence analysis, knowledge base, project vision with frozen decisions, reproducible references, a locked protocol turned into hash-locked tests before any code (RED/GREEN), implementation modules guarded by interface tests, and execution of the declared configuration with provenance, where a failed check sends the work back to the stage that owns the decision. Domain-agnostic. Use whenever the user wants to formalize a research question, turn review findings into a build plan, freeze a protocol before coding, write tests that lock scientific decisions, implement or run a computational experiment that must stay consistent with an approved plan, or audit a pipeline for silent drift from its specification."
---

# Staged research workflow

Source pattern: Dulal, Grandadam, Koch-Janusz, Maksymenko, "Demonstration of a Structured
Agentic Workflow for Applied Quantum Computing Research", arXiv 2610.05304 (Haiqu, 2026),
and Haiqu's AgenticOS case study of the same run. This skill keeps the framework and drops
the domain. What comes from the paper and what is this skill's own adaptation is listed in
"Provenance" at the end.

## The failure this prevents

In the paper, a single-session coding agent given an explicit brief produced working code
and plausible curves every time, yet each run performed a different experiment. Explicit
instructions were silently ignored; nothing crashed. The same thing happens in any domain.
Every lock set in this workflow must cover these **drift classes**:

| Drift class | In the paper's case study | Domain-neutral form |
|---|---|---|
| Scope truncation | core electrons frozen although the brief said to keep all of them | part of the system, data or parameter space dropped to make the problem cheaper |
| Released constraint | fixed atoms allowed to move | a quantity the brief fixes is fitted, tuned or left free |
| Changed path or target | proton left the prescribed axis | a different coordinate, estimand, split or endpoint than the one specified |
| Cheap substitution | interpolated, non-relaxed points instead of re-relaxing at each point | a required step replaced by an approximation or a cached/default value |
| Incomparability | each run's curve came from its own setup | arms of one comparison computed on different inputs, references or code |
| Unreviewed test | a test that passes without checking the property | a check that cannot fail when the decision is violated |

## Principles

1. **A graph of nodes, not one session.** Each stage is a node. A node is an orchestrator,
   bounded specialist subtasks, and at least one critic, and it ends in a structured
   record. The graph is nonlinear: several review nodes may feed formalization, and a
   failed check reopens an upstream node.
2. **Records, not dialogue.** A downstream node receives the upstream records and the
   artifacts they name, never the agents' conversation. Later nodes use a record; they do
   not silently replace it. Each node saves its inputs, results, tests and decisions
   before the next node begins.
3. **Decide before you build.** Every choice that changes what is measured is a **lock**:
   written down, approved by the researcher, turned into a test before any code exists,
   and checked again at every interface and in the run itself.
4. **Locked tests are immutable.** Implementers make them pass and never edit them. The
   orchestrator checks the lock against the manifest hash approved at the gate.
5. **A test that cannot fail is not a test.** Critics look for tests that pass without
   checking the right property, and prove each lock's test can fail.
6. **A failed check returns work upstream** to the stage that owns the violated decision.
   Nothing is patched downstream.
7. **The researcher owns direction and interpretation.** Gates are the researcher's
   decisions. Silence, a missing answer or an earlier general "go ahead" is not approval
   of a specific gate. Ask with concrete options; record the answer verbatim.

## Stage graph

| Node | Paper's node | Output record | Human gate |
|---|---|---|---|
| N0 Inputs | input folder | read-only brief, seed papers, any existing prototype code | – |
| N1 Problem formalization | problem formalization | question, target quantity, candidate workflow, uncertainty sources, scope limits, **brief constraints**, review questions | G1 |
| LR Literature review | literature review nodes | done by a separate literature-review specialist from the N1 review questions; this skill only records the handoff and what came back | – |
| N2 Evidence analysis | literature review analysis | supported claims, gaps, untested transfers, weakly supported workflow steps | – |
| N3 Knowledge base | knowledge-base elicitation | entities and relations with sources | G2 (schema) |
| N4 Project vision | project vision | direction, success criteria, parked alternatives, components and baselines to build, **verifiable claims**, decisions fixed before code | G3 |
| N5 Reproducible references | reproducible references | reference cards: published results the build must reproduce or justify | G4 (selection) |
| N6 Protocol lock + RED | prototype build (red phase) | concrete system/dataset and configuration, requirements, locks, assumptions, test scenarios, failing tests, lock manifest hash | G5 |
| N7 GREEN implementation | prototype build (green phase) | modules behind interface tests, all locked tests pass, lock intact | – |
| N8 Execution and evidence | execution | declared configuration run, run record, validated interfaces, comparable result, caveats | G6 |
| N9 Experiments (optional) | prototype experiments | further runs on the locked build (other backends, scales) | G6 per run |

Dependencies (used by `reopen_stage`): LR←N1; N2←N1,LR; N3←N1,N2; N4←N1,N2,N3; N5←N4;
N6←N4,N5; N7←N6; N8←N7; N9←N8.

N4 fixes direction. It does **not** pick the concrete minimal system; that is selected and
locked by the researcher at N6, when the protocol is fixed for coding.

## Inside every node: orchestrator → specialists → critic → record

1. The orchestrator (you) states the node goal, the upstream records it reads, the method
   or skill relevant to the task, and the compute the node may use.
2. Bounded subtasks go to specialist sub-agents, each in its own sandbox with only the
   records and artifacts it needs. Name the expected output. If sub-agents are not
   available, do the passes yourself in order and write `critic="self-review"` so the
   record shows the review was not independent.
3. At least one critic reviews the draft in a fresh context, given the draft and the
   upstream records only. In order of preference: an independent sub-agent; a
   fresh-context model call that sees nothing but the draft and the records; self-review.
   Write which one it was in `critic=`. The orchestrator adjudicates: every finding is
   resolved in the record.
4. `write_record()` writes the record and logs its hash. `status="approved"` needs the
   critic named, and at a gate the researcher's answer verbatim.

### Critic checklist
- Every claim has a source and an epistemic label; no label upgraded without evidence.
- Nothing fixed in an upstream record is changed (`verify_records()` is clean).
- Overreach: a `supported` claim used as if `established`; missing caveats.
- N1: every explicit instruction in the brief appears in the constraints list, verbatim;
  contradictions and ambiguities in the brief are listed as questions, not resolved silently.
- N5: each reference card's metadata is checked against the source.
- N6: each drift class above is covered by a lock or stated as not applicable, with why.
- N6: `trace_locks()` is clean — every brief constraint maps to a lock or a researcher
  waiver, every lock to a test that exists.
- N6/N7: tests are not tautological (comparing a value with itself, reading the config
  instead of the object the computation used, checking only type or shape, mocking the
  component under test).
- N7: `mutation_check()` — break each lock in the implementation; the locked tests must
  fail. A surviving mutant means the test is too weak: back to N6.
- N7/N8: `verify_lock(root, approved_hash)` is clean.
- N8: `check_run()` is clean; `check_comparable()` is clean for every comparison shown.

## Stage details

**N1 Problem formalization.** Specialists analyze the inputs, check citations, and draft
the formalization and notation. Output: research question; target quantity and how it is
computed; candidate workflow; main sources of uncertainty; scope limits and non-goals;
review questions for the literature stage. Extract every explicit instruction and
constraint in the brief into `records/brief_constraints.tsv` with `add_constraint()`,
quoted verbatim. If the brief contradicts itself, ask; do not choose. G1: the researcher
approves or amends. The record goes to the literature-review specialist.

**LR Literature review (handoff).** Not done here. Record what was handed over (review
questions, scope) and what came back (identifiers and hashes of the committed outputs N2
reads). If N1 is reopened later, the review questions may change: say so to the researcher.

**N2 Evidence analysis.** A critical review of the literature outputs: which claims are
solid enough to rely on, which steps of the planned workflow are weakly supported, which
transfers are untested (shown in setting A, assumed in setting B). Critics challenge
overreach and missing caveats. The result guides N3 and N4.

**N3 Knowledge base.** Extract methods, quantities, datasets, assumptions and open
questions, and their relations, from N1 and N2. Critics drop unsupported links and merge
connections across records. G2: the researcher accepts the schema before pages are
written. Later nodes read the knowledge base instead of rereading long documents.

**N4 Project vision.** A vision specialist proposes candidate directions while the
orchestrator interviews the researcher. Frozen in the record: direction, success criteria,
parked alternatives with reasons, which components and reference baselines must be built
and verified, and which protocol decisions are fixed before code. Decompose the goal into
**independently verifiable claims** ("component X reproduces reference R within T";
"method M matches the exact result on the minimal system within T"). G3.

**N5 Reproducible references.** Reference scouts draft cards for a small set of published
results the build must reproduce or justify: citation, DOI, exact table or figure,
quantity, value, units, conditions, tolerance for "reproduced", how the comparison is run.
The orchestrator verifies doubtful metadata against the source. Where a reference can be
computed exactly or analytically, plan that computation as its own node. G4: the
researcher selects the minimal set. A reference that later cannot be reproduced is either
justified in writing and accepted by the researcher, or the build returns upstream;
tolerances are locked values and are never widened to pass.

**N6 Protocol lock + RED.** Fix the protocol for coding: the concrete minimal system or
dataset, the configuration file, requirements, constraints, assumptions, test scenarios,
module interfaces and the invariant checked at each interface. Register each lock with
`add_lock()` (statement, the key and value a run must report, owning stage, test ids).
Write unit, interface and integration tests; run them; they must fail because the
implementation does not exist, not because of an import typo. Critics review the
specification and the tests. Then `lock_tests()` over the test directory, the config and
the reference values; put the returned manifest hash in the record. G5: the researcher
selects the system, reviews the tests, and approves the lock with that hash.

**N7 GREEN implementation.** Build the pipeline as a chain of modules, each guarded by its
interface test. Implementing sub-agents receive the protocol record and the locked files
in a sandbox. The orchestrator keeps the canonical copy: it takes back implementation
files only, reruns the locked tests itself, and accepts a module when they pass and
`verify_lock(root, approved_hash)` is clean. Then critics run the mutation check. If a
lock looks wrong or cannot be met, the implementer reports it and the orchestrator
reopens N6 or N4 — it is not fixed in code, in the tests, or in `locks.tsv`.

**N8 Execution and evidence.** Run exactly the declared (locked) configuration on the
compute the researcher approved, from committed code. The run reports each locked
quantity as observed in the objects the computation actually used, never echoed from the
config. `write_run_record()` stores code commit, environment, config hash, lock manifest
hash, input hashes and observed values; keep intermediate data, diagnostics and seeds
with the run. Accept the run only when `check_run()` is clean; show a comparison only
when `check_comparable()` is clean. Compare against N5 targets and N4 success criteria.
State caveats where the result is shown, including any derived, mirrored or imputed data.
G6: the researcher starts or authorizes the run and checks the evidence before the result
is called a finding. Variants run to see what happens belong to N9, each with its own
record; report the declared configuration, not the best-looking one.

**Returning upstream.** On a failed check: name the violated lock or record and its owning
stage; `reopen_stage(root, stage, reason)` sets it to draft, marks every dependent record
stale and logs a dated deviation; rerun the chain from there through its gates. A changed
lock needs a new manifest (`lock_tests(..., relock_reason=...)`) approved at G5.
Reopening only withdraws approval, so the orchestrator does it without waiting for anyone;
approving again always goes through the gate. If a weakness is found after a run was
accepted (a surviving mutant, a test that checks an echo), the run is reported as
provisional together with the weakness, and the owning stage is reopened.

**Resuming.** After a break or a compacted context, do not rely on memory: run
`graph_status()`, read the approved records and `locks/locks.tsv`, take the approved
manifest hash from the N6 record, and run `verify_lock()` before touching anything.

## Record template (`records/<node>.md`)

```
# <Node> <name>
upstream: <records read> · gate: <G# or none> · critic: <independent sub-agent | self-review>
## Goal
## Inputs (artifacts, records)
## Content            (claims carry epistemic labels + sources)
## Locks introduced or confirmed   (id | statement | key = value | test ids)
## Decisions          (question | options offered | researcher's answer, verbatim | date)
## Critic findings and resolution
## Caveats and open items
## Deviations         (dated; what changed, why, who approved)
```

Epistemic labels: `established` (reproduced here or textbook), `supported` (published
evidence, not reproduced here), `assumption` (chosen, not evidenced), `open` (unknown).

## Helpers (`kernel.py`, loaded with the skill; standard library only)

Project layout: `inputs/ records/ locks/ tests/ src/ runs/`. All logs are TSV.

| Call | Use |
|---|---|
| `init_project(root)` | create the layout |
| `write_record(root, stage, status, body, approval="", critic="", upstream="")` | write a record, log its hash and the hashes of the upstream records it was built on; refuses `approved` without a critic, and at a gate without the researcher's answer |
| `verify_records(root)` | records edited by hand; approved records whose upstream changed or is no longer approved |
| `reopen_stage(root, stage, reason)` | stage → draft, dependents → stale, deviation logged |
| `add_constraint(root, cid, quote, resolution="")` | one verbatim instruction from the brief; resolution = lock ids or `waived: <researcher's words>` |
| `add_lock(root, lock_id, statement, key, value, owner, test_ids, tolerance="")` | register a lock; duplicates refused |
| `lock_tests(root, paths, note="", dirs=(), relock_reason="")` | hash-lock files and whole directories (plus `locks/locks.tsv`); returns the manifest hash; refuses to re-lock without a reason |
| `verify_lock(root, expected)` | changed, missing or added files; manifest different from the approved hash |
| `trace_locks(root)` | constraint → lock or waiver; lock → existing test id |
| `mutation_check(root, test_cmd, rel_path, old, new)` | break one lock in a copy of the implementation and run the locked tests; `killed` must be True |
| `write_run_record(root, run_id, config, observed, inputs=(), note="")` | run provenance and observed values of locked quantities |
| `check_run(root, run_id, expected)` | lock intact, config is the locked one, code committed, every lock observed with its locked value |
| `check_comparable(root, run_ids)` | runs share lock manifest, code, config and inputs |
| `graph_status(root)` | status of every node plus record problems |

`expected` is the manifest hash the researcher approved at G5. The orchestrator takes it
from the approved N6 record, never from the working tree an implementer touched.

## What the helpers cannot catch

- A run that writes the config value into `observed` instead of reading the object used.
  Only a critic reading the code sees that.
- A lock that was never formulated. Coverage of the drift classes is a review task.
- A false `approval` string. The helper requires the answer; honesty is the agent's part.
- A lock set that is intact but too weak. Passing locked tests prove only what the tests
  check; the mutation check and the critic are what find the rest.
- An implementer who rewrites the whole project directory including `locks/`. The
  orchestrator's canonical copy and the hash approved at the gate are the defence.

## Provenance: paper vs. this skill

From the paper and the case study: the node graph and its node types; orchestrator,
specialists and critics inside a node; records instead of dialogue; human approval at
defined transitions (knowledge-base schema, vision, reference selection, protocol and
system selection); tests derived from the approved protocol, written failing and locked
by hash before implementation; implementation modules guarded by interface tests;
execution of the declared configuration with validation of interfaces, provenance and
caveats; a failed check returning work upstream; critics looking for tests that pass
without checking the right property; humans reviewing the tests, executing the
calculations and checking the evidence.

Adaptations made here: the domain-neutral wording and drift classes; a human gate on the
formalization (G1), because that record is handed to a separate review specialist; the
literature review performed by another specialist rather than by in-graph search nodes;
the epistemic label vocabulary; the brief-constraint trace; the mutation check as the
concrete way to find tests that cannot fail; runtime observation of locked quantities in
the run record; the TSV and sha256 helper implementation. The paper is a demonstration on
one task with five baseline runs and no ablation; it does not show which of its mechanisms
matters most, and neither does this skill.
