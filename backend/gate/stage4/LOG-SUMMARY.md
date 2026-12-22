# The ORBIT quality gate so far: one page (22 Dec 2026)

ORBIT is a student project that helps campus buses cope when one leaves full. An AI agent writes the code; Samy decides and merges. The **gate** is one command that checks every change with numbers and says pass or fail. This page covers 3–22 December: building the gate, then the first full block of work done through it (Block 2, 12 rounds of work). The numbers come from `GATE-LOG.md`.

## The pass marks

| Check | Pass mark |
|---|---|
| Gate files | unchanged, unless Samy approves |
| Code style (lint) | 0 warnings |
| Tests | all pass |
| Flaky tests (the suite again in random orders) | 0 that change their answer, in 5 orders (10 in the full gate) |
| Coverage | every changed line runs; both sides of every branch run |
| Mutation (break the code on purpose; a test must notice) | 100%, after the harmless cases Samy approved |
| Requirement link | every new test names the requirement it checks, or says why there is none |

None was lowered. The suite grew from 217 tests to 633, and the code under mutation testing from 3 files to 6.

## How long it takes

- **Documents only:** about 1 minute.
- **An ordinary task, on GitHub:** 4–5 minutes at the start of Block 2, 10–15 by the end. The target is 10. Almost all of it is mutation testing.
- It was sped up twice on the way (17 and 18 December). Both times the code outgrew the gain within days.

## Tries to green

The agent may try 5 times, then it must stop and ask. It never needed more than 3.

| Task | Tries |
|---|---|
| Arrival-time rule; second bus path; return leg | 1 each |
| Timetable file | 3 (two on a Windows laptop: one was the set-up, one was real) |
| Official timetable, rounds 1 and 2 | 3, 2 |
| Fleet file, rounds 1 and 2 | 2, 2 |
| Direction of travel, rounds 1 and 2 | 3, 1 |
| Expected number of people, rounds 1 and 2 | 1, 1 |

## What each check caught in real work

- **Mutation: nearly everything.** 25 places where the code could be broken and no test noticed, across six rounds. One example: a test file used only one-letter route names, so a wrong way of comparing names went unseen.
- **Mutation also caught a mistake in our own approvals.** One "harmless" case (E-13) was not harmless. A test now covers it.
- **Tests:** one failure, from a leftover temporary file. The cause was found and cleared; it was not re-run until green.
- **Gate files:** red on every change to the gate itself, as designed. Samy approved each one.
- **Style, coverage, flaky, requirement link:** nothing in the logged runs of real tasks. Each was shown to work by breaking something on purpose. They are cheap, and they stop problems before the slow check starts.

## Shortcuts refused

- No test was skipped, loosened or deleted to get to green. (One was deleted together with the code it tested, as agreed beforehand.)
- No new "harmless" case was added in Block 2. Where a break truly made no difference, the code was simplified instead.
- The agent holds Samy's GitHub key, with full rights. It never merged and never used the bypass.
- When the gate was slow, files were not skipped and tests were not made smaller. Changes to the gate went to Samy with before-and-after proof.

## Particular to ORBIT, or useful anywhere?

**Would work in any repo**
- Measure first, then let the owner choose the pass marks.
- Break something on purpose to prove each check can go red.
- Run the unbroken code first in every mutation run. Otherwise "nothing ran" looks like "everything passed".
- Count the mutation results yourself. The tool's own report counts skipped cases as caught.
- Run the tests closest to the broken file first. Same answers, much sooner.
- Match approved exceptions by the code they describe, not by line number, and try to break each one again at every review.
- Check what your test tools do differently on a CI machine. Ours quietly stopped varying its random examples there (see `REPORT.md`).

**Particular to ORBIT**
- 100% marks are realistic because the code is small, new, and mostly plain rules with no network or database.
- Type hints make up about a fifth of all mutants. They are left out because this code never evaluates them; that has to be checked again when the web layer arrives in Block 6.
- Numbers Samy tunes live in `config/`, which is not mutation tested. A wrong value there is caught by the file loaders or not at all.
- One GitHub account means the owner can't formally review his own agent's pull request, so the gate-file check does that job.
