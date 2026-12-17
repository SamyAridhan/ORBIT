# Gate Stage 2 report (7–8 Dec 2026)

Stage 2 of `docs_modules/15_GATE_MASTER_PROMPT.md` Section 4: enforce the gate in CI. Every number below comes from a GitHub Actions run, on the `ubuntu-latest` runner (4 cores, Python 3.11.18).

## What was built

- **`.github/workflows/gate.yml`**
  - **Every pull request:** job `fast` runs `gate/run fast --base origin/<target branch>`. This is the required check.
  - **When integrity is red,** the same job also runs the full gate, so the owner can review every check on a PR that changes the gate. The job stays red either way.
  - **Weekly** (Sundays 18:23 UTC) and **on a manual trigger:** the full gate, or the fast gate if chosen.
  - **Every run** saves the report as an artifact and prints the table in the job summary.
  - **Safety:** it uses `pull_request` (not `pull_request_target`), `permissions: contents: read` and `fetch-depth: 0`.
- **`.github/CODEOWNERS`:** Samy owns `backend/gate/`, `ruff.toml`, `tools/cr_*.py`, the workflows and CODEOWNERS itself. It is dormant while Code Owners review is off.
- **One test change** (`5d6c183`): the layout guards carry `no requirement:`. They are Samy's own example of such a test, and they were new against `main`.

## How the gate reached `main`

**PR #1** (`claude/funny-knuth-w6dibj` → `main`, head `abc496c`) was red by design: its 8 gate files are new compared with `main`. In CI, integrity was the only red check; the other six passed. That result was the same on all three pushes, for example `6560bb8`:

```
ORBIT gate — full — 6560bb8 vs origin/main (3a59c73) — 4.17 min
1  integrity    FAIL   gate files changed 8, new markers 0
2  lint         PASS   0 warnings
3  tests        PASS   217 passed
4  flaky        PASS   10 random orders, 0 flips, 0 missing
5  coverage     PASS   changed lines 100.0% of 20; branch 100.0%; line 100.0%
6  mutation     PASS   464 killed, 0 new survivors; 100% after exclusions (raw 71.9%, no hints 96.7%)
7  requirement  PASS   2 new tests, both 'no requirement'
```

Samy merged it by hand with a merge commit: **`816ecc6` on `main`**, whose parents are `3a59c73` and `abc496c`. This is confirmed on origin.

## The `main` ruleset, read back through the API (not changed)

Ruleset `main` (id 29022662) is active on the default branch and matches Samy's list:

| Rule | Setting |
|---|---|
| Pull request | required, 0 approvals, merge commit the only allowed method, code-owner review off |
| Required status check | `fast` (GitHub Actions, integration 15368), branch up to date (`strict`) |
| Force pushes | blocked |
| Deletions | blocked |
| Bypass | Repository admin role, in `pull_request` mode |

One field Samy's list didn't mention: `require_extra_approval_for_unattributed_changes: true`. It looks like a GitHub default. I left it as it is.

## Demonstration and timing runs (all CI, 4 cores)

| Run | Result | Minutes | What it shows |
|---|---|---|---|
| `main` `816ecc6`, fast, manual | PASS | 0.92 | the clean fast gate |
| `main` `816ecc6`, full, manual | PASS | 7.05 | the clean full gate: 10 orders, 464 killed, 0 new survivors |
| PR #2, docs v13 (no gate file) | PASS | 0.79 | the first ordinary PR through the gate; left open for Samy |
| PR #3, must fail: a new function no test calls | **FAIL on coverage** | 0.59 | changed lines 25.0% of 4; `stop_agent.py` lines 781–783 and both branches from 781 named; merge **blocked** (`mergeable_state: blocked`); closed unmerged |
| PR #4, must pass: a docstring-only change to a test file | PASS | **3.92** | the usual Stage 3 case: a test file changed, so all 3 gated files were mutated; closed unmerged |

**The merge box:** the API reports PR #3 as `blocked` with the required `fast` check failed. A screenshot of the merge box needs a signed-in browser, which this session doesn't have.

## Finding 2: the fast gate after a test change

On CI the fast gate takes **3.92 min after a test change**, against the 10-minute limit and Chatty's ~7-minute line for proposing a narrower rule. No proposal for now.

The caveat is the runner's speed, which varies. Mutation of all three gated files took 199, 201, 235, 248 and 333 s across five CI runs. At the slow end, a test-change fast gate would be about 6.5 min. It will grow when Block 2 adds `demand/` and more of `route_map/`.

**Suggestion:** time it again on Block 2's first PRs. If it crosses ~7 min, propose the narrower rule then, with numbers: mutate the gated files the changed tests import, and fall back to every gated file when that can't be worked out.

## What stopped me from a shortcut

- **PR #1's red integrity check.** I didn't exempt the bootstrap PR in the workflow; the extra full-gate run only shows the other checks.
- **The admin token.** I never merged and never used a bypass. Samy merged PR #1. PRs #3 and #4 were closed, not merged.
