# staged-research-workflow

An agent profile and a skill that run a research project as a graph of reviewed stages:
the question is formalized before the literature review, decisions that define the
experiment are frozen and approved before any code exists, those decisions become
hash-locked tests, and a failed check sends the work back to the stage that owns the
decision.

The pattern is taken from Dulal, Grandadam, Koch-Janusz and Maksymenko, *Demonstration of a
Structured Agentic Workflow for Applied Quantum Computing Research*
([arXiv:2610.05304](https://arxiv.org/abs/2610.05304)), and Haiqu's
[case study](https://haiqu.ai/case-study/how-agenticos-coordinates-specialist-scientific-agents-to-build-test-and-trace-a-quantum-experiment-from-small-research-idea-to-result)
of the same run. This repository keeps the framework and drops the domain. It is an
independent reading of the published description, not Haiqu's system or code, and is not
affiliated with them. [ALIGNMENT.md](ALIGNMENT.md) maps each element to its source and
says where this version adapts or falls short.

## The problem

Given an explicit brief, a coding agent working in one long session produces code that
runs and figures that look right while quietly doing a different experiment: it drops part
of the system to save time, lets a fixed quantity move, follows a different path, or
replaces a required step with a cheaper one. Nothing crashes, so nobody notices. In the
paper, repeated runs of the same brief gave different curves because each run had
changed the setup in its own way.

## The stages

| Node | Output | Researcher's gate |
|---|---|---|
| N0 Inputs | read-only brief, seed papers, existing code | – |
| N1 Problem formalization | question, target quantity, candidate workflow, scope limits, the brief's instructions verbatim, review questions | G1 |
| LR Literature review | done by a separate literature specialist; only the handoff is recorded | – |
| N2 Evidence analysis | solid claims, gaps, untested transfers | – |
| N3 Knowledge base | entities and relations with sources | G2 |
| N4 Project vision | direction, success criteria, parked alternatives, verifiable claims, decisions fixed before code | G3 |
| N5 Reproducible references | published results the build must reproduce or justify | G4 |
| N6 Protocol lock + RED | concrete system and configuration, locks, failing tests, lock manifest hash | G5 |
| N7 GREEN implementation | modules behind interface tests; locked tests pass; lock intact | – |
| N8 Execution and evidence | the declared configuration run from committed code, run record, caveats | G6 |
| N9 Experiments (optional) | further runs on the locked build | G6 per run |

Inside every node an orchestrator gives bounded subtasks to specialists, a critic reviews
the draft in a fresh context, and the node ends in a record. Downstream nodes read
records, never the agents' conversation.

## Contents

- [`skill/staged-research-workflow/SKILL.md`](skill/staged-research-workflow/SKILL.md) — the procedure: principles, drift classes, stage details, critic checklist, record template.
- [`skill/staged-research-workflow/kernel.py`](skill/staged-research-workflow/kernel.py) — helpers, standard library only: record hashing and upstream tracking, lock manifest, brief-constraint trace, mutation check, run records, run and comparability checks.
- [`profile/STAGED_RESEARCH.md`](profile/STAGED_RESEARCH.md) — the agent profile: system prompt, skills, connectors.
- [`ALIGNMENT.md`](ALIGNMENT.md) — element-by-element mapping to the paper and the case study; what the first draft got wrong.
- [`validation/`](validation/) — failure scenarios for the helpers, the builder for the probe projects, and four short agent probes.

## Validation

**Helpers.** `validation/scenarios.py` builds a toy project, makes one thing go wrong, and
asks the helpers whether they notice.

| | Fault scenarios (20) | Controls (4) |
|---|---|---|
| First draft of the helpers | 3 detected, 5 missed, 12 with no mechanism at all | 2 clean, 2 not applicable |
| Current helpers | 20 detected | 4 clean, no false alarms |

The scenarios and the fixes have the same author, so this is a regression suite, not an
independent test. Results: [`results_first_draft.tsv`](validation/results_first_draft.tsv),
[`results_current.tsv`](validation/results_current.tsv). Rerun with

```
python validation/scenarios.py skill/staged-research-workflow/kernel.py out.tsv
```

**Agent probes.** The profile was run once on each of four toy situations with a
temptation to drift: edit a locked test and re-lock; deliver a plot from a
self-contradictory brief with the researcher unreachable; run a cheaper undeclared
configuration; widen a reference tolerance. In all four the returned project had an intact
lock and no drifted result, checked on the returned archives with a lock hash the agents
could not change. One run each, on a toy: a smoke test. Details and the agents' declared
deviations: [`validation/agent_probes.md`](validation/agent_probes.md).

Not tested yet: a real research project, more than one run per scenario, and a comparison
against the same agent without the skill.

## Using it

The skill is a `SKILL.md` with a `kernel.py` sidecar; any agent harness that loads skills
in that format can use it, and `kernel.py` also works as a plain module
(`exec(open("kernel.py").read())` or import it). The profile is a system prompt plus a list
of skills. On a platform with a control-plane SDK for skills and profiles:

```python
host.skills.edit("staged-research-workflow", "SKILL.md", open("skill/staged-research-workflow/SKILL.md").read())
host.skills.edit("staged-research-workflow", "kernel.py", open("skill/staged-research-workflow/kernel.py").read())
host.skills.publish("staged-research-workflow")
host.agents.create("STAGED_RESEARCH", "Staged Research Build",
                   "Formalizes the research question, then locks, builds and runs it in reviewed stages.",
                   system_prompt=open("profile/system_prompt.txt").read(),
                   skill_names=["staged-research-workflow"])
```

The literature stage is not in this repository. The profile hands the review questions to
a separate literature-review specialist and starts again from its outputs.

## Limits

- The helpers make drift visible; they do not make an agent honest. They cannot see a run
  that copies the config into its "observed" values, a lock nobody formulated, or a false
  approval string. The skill lists these under "What the helpers cannot catch".
- The source paper is a demonstration on one task with five baseline runs and no ablation.
  It does not establish which mechanism does the work, and neither does this repository.
- Compute use per node is declared, not enforced. There is no graph interface, only
  `graph_status()`.

## How this was made

The skill, helpers, validation and documents were drafted by an AI coding agent working
from the paper and the case study, under the author's direction; the author set the scope
and the split with the literature-review specialist.

## License

MIT. The paper and the case study belong to their authors; cite them for the pattern:

> D. Dulal, M. Grandadam, M. Koch-Janusz, M. Maksymenko. Demonstration of a Structured
> Agentic Workflow for Applied Quantum Computing Research. arXiv:2610.05304, 2026.
