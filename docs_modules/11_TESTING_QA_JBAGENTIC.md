# Module 11 — ORBIT Testing & QA Automation (JB Agentic Collaboration)
> New module, August 2026. Captures the outcome of the 26 Aug call with Huiming (JB Agentic) and defines
> ORBIT's role as a testbed for an AI-assisted testing/QA automation pipeline (the "software factory,"
> downstream-gate-first approach). Supersedes the pre-meeting prep deck (`orbit_jbagentic_deck.html`) as
> the source of truth for what was actually discussed and agreed — the deck's questions were largely
> answered in this call; see inline notes below for what carried forward unresolved.
> Load this when working on test infrastructure, coverage/mutation/property-based testing setup, or
> anything involving the JB Agentic collaboration.
> **Updated 13 Nov 2026:** ORBIT's design was replaced on 11 Nov 2026. The testing approach is
> unchanged; the *test targets* moved. The Bus Agent constraint hierarchy and the stop claim-lock
> no longer exist. The rule-heavy logic is now the Coordinator (whole-route count, confirmed
> overflow, the three spare-bus cases, the approval flow), and the concurrency invariant is
> "one spare, at most one job; one overflow, at most one response". What Huiming and Samy said
> on 26 Aug is kept as said; notes marked "(Nov 2026)" map it to the current design.

---

## Where This Fits

Two threads converge here:
1. **ORBIT's own build** — the MAS backend needs real tests regardless of any collaboration.
2. **JB Agentic's "software factory" research** — Huiming's broader AI-assisted SDLC automation project. ORBIT is one of (likely several — Huiming runs a parallel experiment on her own repo, "fizzy") initial testbeds.

This module governs the testing/QA/JB-Agentic side only. It does not change ORBIT's product design (see `01`/`02`/`03`/`08`/`09`) or PSM scope (`00`). This work sits in the same Buffer-Sprint/internship-weekends window as the MAS backend build — it is not FYP-panel-facing content unless deliberately folded into PSM2 later.

---

## Samy's New Role — Context for the Testing Work Ahead

- Joined **Keysight** on a software QA / internship track — the team builds software that interfaces with hardware test controllers, for customers including Samsung and Intel.
- Immediate responsibility includes writing automated tests.
- Background in Java/JavaScript; will be writing **Python** for upcoming tasks — directly transferable to ORBIT's Python MAS backend.
- Company provides Copilot-style AI tooling to full-time devs; not yet available to Samy as an intern.
- Enterprise AI governance (company accounts, regional data residency) came up as the mechanism that makes AI tooling viable at a company handling proprietary/customer data — worth remembering if the JB Agentic tooling ever needs an "enterprise-safe" framing later, not actionable now.
- This is real-world QA context running in parallel with ORBIT, not something this module tracks in detail — noted here only because it's directly relevant to why Samy is well-placed for this collaboration.

---

## The Joint Vision — "Software Factory" (Huiming's Framing)

Huiming's broader thesis: automate the full SDLC — requirements → design → build → test → deploy — with AI progressively taking on each stage.

**Key hypothesis, and why testing comes first:** upstream automation (coding/design) is fundamentally limited by the lack of robust downstream gates. Fast code generation isn't safely releasable without high-confidence tests. So: build test/validation automation and confidence *first* — that's what unlocks safely automating the earlier stages later.

This is why the collaboration is scoped to testing/QA specifically, not "help build ORBIT's features." The JB Agentic angle is about proving out the test-automation layer, using ORBIT as one real testbed among others.

**Proposed agent lifecycle (PR-based workflow):**
```
Agent creates branch
  → implements change (or generates tests)
    → runs local CI checks (coverage, mutation, flakiness, style/lint)
      → receives measurable, structured feedback
        → iterates until metrics clear defined thresholds
          → push / merge
```
This requires CI-visible, enforceable numeric thresholds (coverage %, mutation kill rate, flaky-test rate) — not review-by-vibes.

---

## Testing Techniques Confirmed In Scope

| Technique | What it checks | Tooling named by Huiming | Status for ORBIT |
|---|---|---|---|
| Line/branch coverage | Are new/changed lines exercised by a test | Standard, language-agnostic | Baseline — easy to hit, necessary but not sufficient on its own |
| Mutation testing | Do tests actually fail when code is subtly broken (mutants) | JS/C#/Scala: **Striker** *(see note below)*; Python: **MutPy, cosmic-ray** | Confirmed as the core quality metric — expensive but "more viable with automation/parallelization" |
| Flaky-test detection | Tests that pass/fail non-deterministically with no code change | Randomized test order, repeated runs (general technique) | Confirmed important — flaky tests specifically undermine trust in *agent-driven* PR pipelines |
| Property-based testing | Invariants checked against many generated inputs, not hand-picked examples | Python: **Hypothesis** | Confirmed as the approachable entry point — LLMs can help generate the invariant list from requirements/rules |
| Code style / linting | Maintainability, actionable warnings an agent can act on | Static analysis / lint tools generally | Confirmed as part of the pipeline, lower priority than the above |

> ⚠️ **Tooling name note:** "Striker" is very likely **StrykerJS / Stryker.NET / stryker4s** (the real project name) — kept as spoken in the auto-transcribed notes rather than silently corrected. Verify exact package names before actually wiring anything up.

**Not discussed live in this call, but still relevant** (from the three reports reviewed just before this meeting): assertion-density linting, second-agent/LLM-as-judge review, differential testing, metamorphic testing, fault injection, test-smell detection. These remain a useful superset — see the reconciliation section below.

---

## ORBIT's Role as a Testbed — Confirmed, Concrete

Agreed reasons ORBIT (specifically the Python MAS backend, once it exists) is a good testbed:

- **Deterministic, branch-heavy rule logic** — capacity thresholds, scheduling constraints. *(Nov 2026: this is now the Coordinator's rules — the whole-route count, the confirmed-overflow trigger, the three spare-bus cases, the manager's setting and timeout — plus the Bus Agent's source-priority and hold rules. See `01_AGENT_DESIGN.md`.)*
- **Priority/resource contention among agents** — named explicitly in the call: *"resource claim conflicts where multiple agents try to claim the same bus stop."* *(Nov 2026: the contended resource is now the spare bus. Two overflows can want the same spare; one overflow can be reported twice.)*

**Confirmed ORBIT-testbed use cases:**
1. Branch/line coverage improvements
2. Property-based tests expressing invariants — capacity constraints, and **no double-claim of the same resource** (new, concrete — see below)
3. Mutation testing to validate whether generated tests catch injected faults
4. **Agent-to-agent coordination tests** — concurrency / ordering / flakiness, specifically on the spare-assignment race *(Nov 2026; was "the Bus Agent claim-lock race")*

**Scope clarification confirmed by this call:** "agent-to-agent coordination tests" here means **ORBIT's own Stop Agent / Bus Agent / Coordinator MQTT coordination**, tested with concurrency-focused techniques (flaky-test detection, ordering randomization). This is a different concern from "managing tasks across multiple coding agents" (Claude → Codex handoffs), which is about how JB Agentic's *skills themselves* get built and chained, not about ORBIT's runtime code. Both are real and both matter — this call's substance was about the first one. The second remains open, unresolved by this session (see the pre-meeting deck for that context).

---

## Concrete Test Target: the One-Job Invariant (replaces "no double claim")

The August version of this target was "at most one Bus Agent may hold the claim for a stop". That claim-lock no longer exists. The invariant with the same shape in the current design:

> **Invariant:** one spare gets at most one job at a time, and each overflow gets at most one response. If two overflows want the same spare at the same moment, exactly one gets it and the other is told no spare is available — never both. If the same overflow is reported twice (driver tap and "still waiting" taps), it is answered once.

A second property worth the same treatment:

> **No departure is taken away:** across any sequence of overflows, approvals, refusals and timeouts, no scheduled departure is removed or made later by an overflow response; and a scheduled bus is told to leave early only after a spare's driver has accepted the job of covering the original time.

Candidate approach: Hypothesis stateful testing (`RuleBasedStateMachine`) over the Coordinator, with rules for "overflow confirmed", "manager approves / skips / doesn't answer", "driver says OK / Can't / nothing", "trip ends". Then a flaky-test pass, since this is async, message-driven code. Tracked in Block 9's Testing Session (`12_BUILD_MILESTONES.md`); test cases TC117–TC119 and TC125 in `01_AGENT_DESIGN.md`.

Smaller properties earlier in the build: the demand level never goes down when the count goes up (Block 1); one person is never counted at two stops at once (Block 1); one token is never counted more than once at a stop and route, across any mix of "I'm waiting", "still waiting" and "changed bus" signals (Block 1); in the whole-route count, people waiting = people boarded + people left (Block 4).

---

## Reconciliation With the Pre-Meeting Reports

Before this call, three reports were reviewed: coverage as a necessary-but-weak floor, mutation testing as the strongest single signal, and eight complementary guardrail techniques (property-based, metamorphic, assertion-density, test-smell, differential, fault injection, second-agent review, flakiness).

**Confirmed to match the reports:**
- Coverage = necessary floor, not a target — matches the coverage report exactly.
- Mutation testing = the core quality signal — matches the mutation report exactly.
- Flakiness detection flagged as important specifically because it undermines agent-driven pipelines — matches the complementary-techniques report's "must-have before mutation testing" framing.
- Hypothesis named specifically for Python property-based testing — matches the complementary-techniques report's tool table exactly.

**What this call added beyond the reports:**
- A concrete PR-based agent lifecycle with enforced CI thresholds — the reports covered *techniques*; this call covered the *workflow* those techniques sit inside.
- The claim-lock race condition named as a specific, real ORBIT test target — the reports were generic; this ties directly to ORBIT's actual architecture. *(Nov 2026: now the spare-assignment race — same kind of target.)*
- The "software factory" / downstream-gate-first framing as the *strategic reason* testing comes first — not covered in the reports.
- A productization angle (open-source tooling now, consulting/training later as the monetization path) — business context, not technical, but useful to know why Huiming is investing time here.

**What the reports covered that this call didn't reach:** second-agent/LLM-as-judge review, differential testing, metamorphic testing, test-smell detection, assertion-density linting specifically. Not off the table — just not this session's focus.

---

## Decisions & Next Steps

**Samy:**
- Continue building the MAS backend with testability as an explicit design concern for the rule-heavy logic.
- Experiment with Hypothesis (property-based) and a Python mutation-testing tool (MutPy or cosmic-ray) on ORBIT once there's real code to test against. *(Done in the Block 1 Testing Session: cosmic-ray chosen, MutPy does not run on Python 3.11 — see "First Testing Session" above.)*
- Weekend-paced, part-time — consistent with the existing internship constraint (`00_MASTER_CONTEXT.md`).
- Share progress with Huiming informally; no fixed cadence.

**Huiming:**
- Running a parallel experiment on her own repo ("fizzy") — a separate JB Agentic testbed, not part of ORBIT.
- Building the initial pipeline: coverage → branch coverage → flaky detection → mutation testing → LLM-assisted remediation.
- Will share research notes, tools, and reference links as they develop.

**Joint:**
- ORBIT confirmed as a live testbed for: coverage, the mutation feedback loop, flaky detection, property-based testing, and agent-coordination testing (claim-lock in August; the one-job invariant since Nov 2026).
- Reconvene ad-hoc — no fixed schedule.
- If early results are promising: incremental open-source release of discrete skills/plugins (e.g., "a plugin that sets up coverage + mutation checks and agent scaffolding").

---

## Open Questions — Carried Forward, Unresolved

Surfaced in the call but not answered. Worth keeping visible for the next conversation with Huiming rather than something to resolve solo:

- What exact CI thresholds (coverage %, mutation kill rate, allowed flaky-test rate) should gate an agent PR merge? *(For ORBIT: answered by the quality gate — Samy picks them from measured numbers; see above.)*
- How should tests tie back to requirements/specs, so an agent can check a test actually verifies a functional requirement — not just that it passes? (Spec-driven testing.) *(Nov 2026: ORBIT now has a concrete hook for this — every test case in `01` names a requirement ID from `14_SYSTEM_REQUIREMENTS.md`. Worth showing Huiming.)*
- What CI strategy keeps mutation testing practical at PR-level for ORBIT specifically (targeted/diff mutation, sampling, parallelization)? *(First answer, 3 Dec 2026: changed lines only plus parallel batches — see "Gate Stage 0" above.)*
- How much of this can be automated across different repo layouts/languages vs. needing repo-specific setup? (ORBIT spans Python + JS — a live test of exactly this question.)
- Is there value in an LLM *executing* tests directly rather than generating test code — practical/measurable enough for production use?

---

## Reference Links

- Excalidraw diagram (Huiming, shared in this call): https://excalidraw.com/#json=SFjVytcm2B6EwbmHQ9Lbx,NsTc_cdN1YWjuvs5jjq89Q
- "Factory AI" — referenced as an existing "software factory" / early coding-agent-with-monitoring concept (name only, not independently verified).
- Stripe "Minion" — referenced as a production example of agent-assisted development (name only, not independently verified).

---

## The quality gate — adopted 3 Dec 2026

Samy refined the testing approach from this collaboration into his **Gate Master Prompt** (a claude.ai artifact; tried first on another of his projects, where it worked well) — the latest version of the JB Agentic framework. ORBIT adopted it on 3 Dec 2026. ORBIT's copy, with its setup table filled in, is **`15_GATE_MASTER_PROMPT.md`**.

What it adds to what this module already describes:
- **One command, two speeds.** A fast gate on every change (mutation only on the files touched, within about 10 minutes) and a full gate at the end of each block.
- **Checks in a fixed order, cheapest first:** gate integrity → lint → tests → flaky check → coverage → mutation → requirement link.
- **The owner sets the pass marks, after measuring.** This settles the open question below about CI thresholds: Samy picks them from the Stage 0 numbers, with "never worse than the baseline" as the rule that always holds.
- **An exclusions file** that records every approved equivalent mutant or skip, with its reason and who approved it — the 181 Block 1 acceptances are its first rows.
- **Every test names its requirement** — ORBIT's TC and requirement IDs already make this possible.
- **The agent may never change the gate to pass the gate.**

---

## Gate Stage 0 — the first measurement (3 Dec 2026)

Coddy measured the repo before any gate rule existed (`15` Section 0B has the full table). In short: 217 tests, 0 flips in 10 random orders, 100% lines and branches, mutation 464 of 645 killed — 71.9% raw, 96.7% without type-hint mutants, 100% once Samy's approved exclusions are left out. The whole measurement took about 6 minutes; mutation ran in parallel batches, one per file, each with its own source copy and control run.

Samy chose the pass marks the same evening: the "one step up" set — 0 flips in 5 orders in the fast gate, 100% changed-line and branch coverage, 100% mutation after approved exclusions, 0 lint warnings with the rule set written down, and every new test naming a TC or requirement ID (or saying `no requirement: <reason>`).

**Worth taking to Huiming — true of any repo, not just ORBIT:**
1. **cosmic-ray's own report counts a skipped mutant as killed.** Once mutants are filtered (type hints left out, or `cr-filter-git` for changed lines), `cr-report` overstates the score. ORBIT takes every number from its own triage script reading the raw results.
2. **Mutating only the changed lines misses a test-only change.** Weakening an assertion touches no source line, so a changed-lines filter runs zero mutants and the gate stays green. When a test file changes, the files those tests exercise have to be mutated.
3. **A linter's defaults are a moving target.** "No new warnings" means nothing until the rule set is written into a config file and the linter's version is pinned.
4. **Requirement links need an honest way out.** Some tests check something that isn't a requirement (a guard that agent code never imports the simulator). Forcing an ID there produces made-up links; a visible `no requirement: <reason>` keeps the count honest.

This also gives a first ORBIT answer to the open question about mutation testing at pull-request level: mutate only the changed lines (`cr-filter-git`), in parallel batches — seconds for a small change, about 4 minutes for a change touching the whole Stop Agent.

**Stage 1 (7 Dec 2026)** built the gate; every deliberate break turned the right check red. One lesson for Huiming: the rule that closes the test-only hole (a test file changed → mutate every gated file) makes the slow path the *normal* path, because nearly every real change adds a test. On ORBIT's three files that is 5.6 minutes on 4 cores and 8.5 on 2 — fine today, tight against a 10-minute fast gate as the code grows. Mutating only the files the changed tests import is the likely next step.

**Stage 2 (8 Dec 2026)** put the gate in GitHub Actions and protected `main`: a pull request that added code no test runs was shown red and blocked; a harmless test change was green in 3.9 minutes on GitHub's 4-core runner. One more lesson for Huiming: the same mutation run took anywhere from 199 to 333 seconds across five CI runs, so a time limit needs headroom for the runner's slow days, not just its average. And one about agents: Coddy works through Samy's own admin token, so GitHub can't tell the agent from the owner — "the agent never merges or bypasses" has to be a written rule until the agent has its own, lesser identity.

---

## First Testing Session — Block 1, Stop Agent (Nov 2026)

What actually happened when the testing approach above met real code. Run by Coddy on `agents/stop_agent.py` and `contracts/departure.py`, Python 3.11. Commits `c057de8`, `2d25771`, `854e5e0`.

**Tools**
- **MutPy does not run on Python 3.11.** It installs, then most mutants crash (an `AttributeError` that points at how it loads mutated modules, which `@dataclass` needs). Its one reported "survivor" failed 6 of 7 tests when applied by hand — so its score would have been wrong, not just missing.
- **cosmic-ray 8.9.0 runs cleanly** and is the tool going forward. Config in `backend/cosmic-ray.toml`; a triage script that sorts survivors in `backend/tools/cr_triage.py`.
- Test-only tools now live in `requirements-dev.txt`; `requirements.txt` is what a deployed backend needs.
- 574 mutants at about 9 seconds of test suite each: roughly 30–80 minutes. Relevant to the open question about mutation testing at pull-request level.

**Order that worked:** coverage → remaining property tests → flaky check (12 random orders, extra state-machine seeds) → **an unmutated control run** → mutation run → triage every survivor.

**Baseline:** 385 of 574 killed after triage.
- **67.1% raw** — misleading on its own: 165 of the survivors are mutants inside type hints that Python never evaluates.
- **94.1%** leaving out the type-hint mutants.
- **100%** of the mutants not proposed as equivalent.

**Lessons worth taking to Huiming:**
1. **A raw kill rate is not a usable CI threshold.** Here, 29% of all mutants sat in code that never runs. A gate on the raw number would either be set uselessly low or fail forever. Filtering equivalent noise has to come before any threshold — this directly informs the open question about CI thresholds below.
2. **Always run an unmutated control first.** Twice in this project a harness fault made "every mutant survived" look identical to "nothing ran" (a missing folder in the scratch copy in Task 7; a killed background job leaving a mutant in the copy in this session). The control is what tells them apart.
3. **Hand-made and tool mutants cover different ground, with little overlap.** 14 hand-made mutants (Tasks 6–8) targeted the rule each task had just built; all were killed. The tool found 22 real gaps the hand-made ones missed, all at the edges — zero values, scan order and ties, value vs identity, immutability, function signature shape. The tool, in turn, cannot express statement deletion or multi-part changes that the hand-made ones could.
4. **A sampled property test can miss a boundary.** The "level never goes down" property missed a mutant until the 4 / 15 / 30 boundaries were pinned as explicit cases. Hypothesis plus explicit edge cases, not instead of them.
5. **Accepting a mutant is a decision about what the tests are allowed to miss**, so it is reviewed, not decided by the tool runner. Some acceptances are conditional — type-hint mutants become live if a framework evaluates hints; "same object back" mutants become live if code relies on identity — and are written down with the block where they need a re-check.

---

## A Note for Huiming's Thread: the Design Review as a Gate (Nov 2026)

The whole-system review (17 Oct – 11 Nov 2026) replaced ORBIT's agent design before most of it was built. Three Stop Agent tasks had been built and unit-tested to the old spec; two of them need rework. That is a small, real example of the "downstream gate" idea one level up: tests that rigorously verify the wrong behaviour are false confidence, so the question "does the spec say the right thing about the real world?" has to be asked before the mutation run, not after. The Block 1 Testing Session was deliberately not run on the old Stop Agent for this reason.

---

## What This Module Does NOT Cover

- ORBIT's product design, scope, or PSM framing — see `00`/`01`/`02`/`03`/`08`/`09`.
- The Codex-as-subagent (`codex-plugin-cc`) workflow — a separate, earlier thread (see the prep deck, `orbit_jbagentic_deck.html`), still valid but not re-covered in this call.
- Keysight's internal codebase or work — out of scope entirely, mentioned only as context for Samy's growing Python/QA fluency.
