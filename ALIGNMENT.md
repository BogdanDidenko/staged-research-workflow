# Alignment with the paper and the case study

Sources:

- Dulal, Grandadam, Koch-Janusz, Maksymenko. *Demonstration of a Structured Agentic Workflow
  for Applied Quantum Computing Research.* arXiv:2610.05304 (v1, 4 Oct 2026).
  https://arxiv.org/abs/2610.05304
- Haiqu case study, *How AgenticOS coordinates specialist scientific agents to build, test,
  and trace a quantum experiment.*
  https://haiqu.ai/case-study/how-agenticos-coordinates-specialist-scientific-agents-to-build-test-and-trace-a-quantum-experiment-from-small-research-idea-to-result

This repository is an independent, domain-neutral reading of that pattern. It is not
affiliated with or endorsed by Haiqu, and it does not contain their system or their code.

## Element by element

| Element in the paper / case study | Where it is here | Status |
|---|---|---|
| Project unfolded into a nonlinear graph of multi-agent nodes (Sec. 2, Fig. 1, App. A.1) | Stage graph N0–N9 with explicit dependencies; `DEPENDS` in `kernel.py` | from the paper |
| Inside a node: orchestrator holds the goal, bounded specialist subtasks, critic agents review before a structured record is written (Sec. 2) | "Inside every node" | from the paper |
| Downstream nodes receive the record, not the agent dialogue (Sec. 2) | Principle 2; `write_record`, `verify_records` | from the paper; hashing is this repo's implementation |
| Read-only input folder with the brief, a seed paper, local prototype code (App. A.1) | N0 | from the paper |
| Problem formalization: target observable, candidate workflow, uncertainty sources, scope limits; critics review claims and epistemic labels (App. A.1) | N1 | from the paper; the four-label vocabulary is this repo's |
| Literature review nodes: scoped search agents, ranked memos, literature index (App. A.1) | LR, done by a separate literature specialist; only the handoff is recorded | **adapted** |
| Literature review analysis: solid claims, weakly supported steps, untested transfers; critics challenge overreach (App. A.1) | N2 | from the paper |
| Knowledge-base elicitation; researcher accepts the ontology schema (App. A.1) | N3, gate G2 | from the paper |
| Project vision: candidate directions, interview, frozen direction, success criteria, parked alternatives; components and baselines to build; decisions fixed before code (Sec. 2, App. A.1) | N4, gate G3 | from the paper |
| "Vision fixes direction. It does not yet select the minimal molecular model" (App. A.1) | N4 does not pick the concrete system; N6 does | from the paper (corrected in this revision) |
| Decomposition into independently verifiable claims and baselines (Sec. 1) | N4 "independently verifiable claims" | from the paper |
| Reproducible references: reference cards, metadata verified, researcher selection gate; build must reproduce or justify (App. A.1) | N5, gate G4 | from the paper |
| Downstream nodes may be analytical (exact computation) or numerical (Sec. 2) | N5: exact or analytical reference computations planned as their own node | from the paper, stated briefly |
| Approved protocol and baselines turned into immutable unit and integration tests before any code; red phase records requirements, constraints, assumptions, test scenarios (Sec. 2) | N6 | from the paper |
| "RED: write failing tests, lock by hash" (Fig. 1) | `lock_tests`, manifest hash in the N6 record | from the paper |
| A human selection step locks the toy system; humans reviewed the generated tests (App. A.1, LLM-use disclosure) | Gate G5: system selected, tests reviewed, lock approved | from the paper |
| Implementation modules guarded by interface tests (Fig. 1, panel 3) | N7: chain of modules, interface test at each interface | from the paper |
| Sandboxed sub-agents, adjudicated by orchestrators; orchestrator confirms tests remain unchanged while the code passes (Sec. 1, App. A.1) | N7: orchestrator keeps the canonical copy, reruns locked tests, `verify_lock(root, approved_hash)` | from the paper |
| Critics look for tests that pass without checking the right scientific property (case study) | Critic checklist; `mutation_check` | idea from the case study; the mutation check is this repo's concrete procedure |
| Electron count, geometry and target quantity written into configuration and tests, and checked again as the work progressed (case study); "a test at every interface before a barrier is accepted" (Sec. 4) | Locks with key/value; `write_run_record` observed values; `check_run` | from the paper; runtime observation is this repo's implementation |
| Execute the declared configuration; validate interfaces, provenance, caveats; comparable result (Fig. 1, panel 4) | N8; `check_run`, `check_comparable` | from the paper |
| Saved configuration, scan data, tests, diagnostics, caveats, review decisions (case study) | Run record plus intermediate data kept with the run; records keep decisions verbatim | from the case study |
| A failed check returns work to the relevant upstream stage (Fig. 1) | "Returning upstream"; `reopen_stage` | from the paper |
| Humans executed the calculations and checked the reported evidence (LLM-use disclosure) | Gate G6 | from the paper's disclosure, turned into a gate here |
| Prototype experiments node (hardware backends); not executed in the paper | N9, optional | from the paper |
| Baseline failures: frozen core despite the instruction, moved atoms, off-axis path, interpolated points, incomparable curves (Sec. 4, case study) | "Drift classes" table; brief-constraint trace (`add_constraint`, `trace_locks`) | failure modes from the paper; the trace is this repo's |
| Controlled flow of computational resources (abstract) | A node states the compute it may use | **weaker than the paper**: declared, not enforced |
| Project graph as an interactive interface (App. A.1, Fig. 3) | `graph_status()` text output | **not reproduced** |
| Task-relevant methodologies supplied to nodes (abstract) | A node names the method or skill it uses | from the paper, stated briefly |

## What the first draft got wrong, and what changed

The first draft of this skill was checked against both sources and against 19 failure
scenarios (`validation/`). Changes that brought it closer to the paper:

1. The concrete minimal system was chosen at formalization. In the paper, vision fixes the
   direction and the system is selected and locked by the researcher at the build stage.
2. The stages were a linear list. The paper's graph is nonlinear; dependencies are now
   explicit and reopening a stage marks its dependents, not "everything after it".
3. Nothing traced the brief's explicit instructions to locks, although an ignored explicit
   instruction is the paper's central failure. Added the brief-constraint trace.
4. Locks were prose. They are now registered with the quantity a run must report, so the
   lock is checked in the run itself, not only in unit tests.
5. The lock could be bypassed by re-locking, by adding a file to the test directory, or by
   editing the lock list. The orchestrator now verifies against the hash approved at the
   gate; directories are locked; the lock list is part of the manifest.
6. Execution had no check that the declared configuration was the one run, that the code
   was committed, or that arms of a comparison shared inputs.
7. Approval could be recorded without the researcher's answer or without a critic.
8. The human role stopped at the protocol. Following the paper's disclosure, the
   researcher also reviews the tests (G5) and authorizes the run and checks the evidence (G6).
9. The skill did not say which parts are the paper's and which are additions. It does now.

## Limits of the evidence

The paper is a demonstration on one task. Its baseline comparison has five runs, the
structured workflow received human approvals that the baseline did not, and there is no
ablation. It shows that the failure mode exists and that this process avoided it once; it
does not show which mechanism is responsible. Nothing here has been tested on a real
research project yet; the validation in this repository is a toy project and four short
agent probes.
