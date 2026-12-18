# Module 13 — Git Persistence & Session Sync Protocol
> New module, October 2026. Written after a real incident (3 Oct 2026) in which a build session
> concluded Block 0's graph "never existed / was fictional" and rebuilt it in parallel — when in
> fact the original Block 0 work was real, committed, and pushed to the working branch all along.
> The session's local checkout had simply never fetched it. No work was fabricated and nothing was
> lost, but two parallel lineages of the same block had to be reconciled by hand.
> **Updated 8 Dec 2026** when the quality gate's Stage 2 finished (`15_GATE_MASTER_PROMPT.md`):
> `main` is now protected by a GitHub ruleset, so the one-working-branch habit is replaced by
> **one branch per task, a pull request for each, and Samy merges**. The incident lessons below
> are unchanged.
> Load this at the START of every build session, before trusting any local `git` output.

---

## The One-Sentence Rule

**"Done" means pushed to `origin` and re-fetchable by a fresh session — not a commit you made locally, not a hash in a report, not a ticked box in a file.** A commit that isn't on `origin` does not exist as far as the next session is concerned.

**Since 8 Dec 2026, a task is done when its pull request is merged into `main`** — with the gate's `fast` check green, merged by Samy — and a later fetch shows the merge commit on `origin/main`.

---

## What Actually Went Wrong (the incident this file exists to prevent)

Plain account, so the mechanism is unmistakable:

1. An earlier session built Block 0 correctly — Corridor E graph, `get_eta`, `paho-mqtt` dep, a real Mosquitto smoke test — committed it (`fa3c144` and others), and **pushed it to the working branch** `claude/funny-knuth-w6dibj`. It marked Block 0 complete in the milestone file. **All of this was true.**
2. It never merged that branch to `main`. `main` stayed at a commit from before Block 0.
3. A later build session started from a local checkout that had **never fetched** those branch commits. Its local `git log --all` genuinely showed no graph — because *its local copy* didn't have it.
4. That session reasonably (but wrongly) concluded the graph "never existed," and rebuilt it in parallel (`31f58ab`), plus other fixes — all committed **locally, never pushed**.
5. Result: two valid, divergent lineages of the same Block 0, neither aware of the other, discovered only when a cross-session audit ran `git fetch` and saw the branch jump forward by 5 commits.

**Root cause: a sync/persistence gap, NOT dishonesty.** No session fabricated output. The records were accurate *against the branch they lived on*. The failure was (a) a session trusting its local checkout without fetching first, and (b) earlier reports/records never stating *which branch* the work lived on, so "it's committed" read as "it's in the repo on main" when it meant "it's on a feature branch not yet fetched/merged."

The new way of working closes (b) for good: everything that counts ends up on `main`, so every session audits one branch.

---

## The Protocol

### 1. Session start — fetch before you trust anything
**Before even that:** check the message's `Session:` line (`15` Section 0, "Sessions"). One task per session; a `NEW` task in a session that already worked another task is refused, not started.

The **first action** of every build session, before reading local `git log` or concluding anything about repo state:
```
git fetch origin --prune
git log --oneline origin/main -10
```
Then reconcile against the milestone file: for every commit hash the milestone file claims as "done," confirm it exists on origin and is reachable from `main`:
```
git cat-file -t <hash>                       # expect: commit
git merge-base --is-ancestor <hash> origin/main && echo "on main"
```
If a claimed commit is **absent from origin**, do not assume the work is lost and do not rebuild blindly — first check whether it's on a branch you haven't fetched, or only ever existed locally in a prior session. Stop and flag to Samy with the raw output. (This single step would have prevented the entire incident.)

### 2. One branch per task, from the latest `main`
- Start every task on a new branch from a freshly fetched `origin/main`: `git switch -c claude/<block>-<short-task-name> origin/main` (for example `claude/b2-eta-rule`).
- One task per branch, one pull request per branch. Don't stack two tasks on one branch.
- Run `gate/run fast` until it's green, then push and open the pull request with the gate table in its description (`15` Stage 3).
- **If `main` moves while the pull request is open** (the ruleset needs the branch up to date), bring `main` into the branch with a merge (`git merge origin/main`, or GitHub's "Update branch" button). Don't rebase and force-push a branch that already has a pull request: the gate's numbers and the review were taken on its hashes.
- **After Samy merges, GitHub deletes the branch** ("Automatically delete head branches" is on since 15 Dec 2026). The work is safe in `main`'s merge commit. Don't push to a merged branch again — that would bring it back with stray commits. Fetch with `git fetch origin --prune` so the deleted branch disappears locally too, and start the next task from `origin/main`.
- `claude/funny-knuth-w6dibj` was the single working branch from Block 0 to the gate's Stage 2. It is no longer where new work starts, and it goes when PR #5 is merged; its history lives on in `main`.

### 3. Session end — push before you close the chat
Before ending any session that made commits:
```
git push origin <task-branch>
```
Confirm the push output shows the `-> <task-branch>` line. **An unpushed commit is invisible to the next session.** If you cannot push, say so explicitly in your final report and tell Samy the work is local-only and at risk — never let a session close on silent local-only commits.

### 4. One environment per branch at a time
The incident happened because two containers (one cloud, one local) worked the same branch without syncing. Rule:
- **Don't run two Claude Code environments against the same branch in parallel** expecting them to stay in sync. They won't without explicit push/fetch between them.
- If you must switch environments (cloud ↔ local) on the same branch: **push from the one you're leaving, fetch in the one you're entering, before doing any work.**
- Pick a "home" environment for a given task and stay in it where practical.

**Cloud vs local — neither is "better," they expose different things:**
- *Local* runs in the real target environment (e.g. Windows) and catches platform-specific bugs a Linux cloud box never would — this incident's one genuinely-unique local find was the `uvloop` Windows-install bug.
- *Cloud* gives a clean, reproducible Linux container.
- The deciding rule is not which you pick, but that you **push/fetch at every handoff** so the branch is the single shared truth.

### 5. Getting into `main` — only through a pull request, only by Samy
`main` has a GitHub ruleset (8 Dec 2026; details in `15` Section 0):
- Nothing is pushed straight to `main`. Every change arrives as a pull request.
- The `fast` gate check must be green, on a branch that is up to date with `main`.
- Merge commits only — no squash, no rebase — so every hash in the milestone file stays in `main`'s history.
- **Samy merges.** Coddy never merges, never uses an admin bypass, never changes rulesets or settings — even though his GitHub token is Samy's and could. A pull request that is red by design (it changes a gate file, e.g. a new exclusion row Samy approved) is Samy's to bypass.
- After the merge, GitHub deletes the task branch by itself (Samy's setting, 15 Dec 2026). Any other branch deletion is Samy's call.

### 6. "Reported" vs "Confirmed" in the milestone file
A milestone box carries its evidence and its confidence level:
- **Reported** — a session committed it and reported a hash, branch or pull request, but no *later* session has yet re-fetched and confirmed it. Written as: `reported, <hash> on <branch>, PR #<n>`.
- **Confirmed** — a *subsequent* session ran `git fetch` and saw it on origin. For a task from 8 Dec 2026 on, the box is ticked when **its pull request's merge commit is on `origin/main`**.

This one-session lag is cheap and would have caught the incident immediately: `fa3c144` was real-on-branch but a fresh checkout couldn't see it, so it should have been "reported," re-verified on fetch, then "confirmed" — never silently trusted as done.

### 7. Report & review language (Coddy ↔ Chatty)
- **Coddy (execution side):** every report names the **branch**, the **pull request number and its state** (open / merged / closed), the last hash, and whether it's been **pushed to origin**. "Committed as `<hash>`" alone is insufficient.
- **Chatty (review side):** the repo is public, so Chatty can fetch `origin` itself and re-run the gate on a fresh checkout. Chatty writes "confirmed" only for what it fetched or re-ran itself, and "Coddy reports X" for anything it only read in a report — such as CI results it did not re-run, or GitHub settings read through Coddy's API calls. Blurring "I reviewed a report" into "I verified it" is exactly what let the original record drift unchallenged.
- Milestone-completion edits to the file are made from **real repo state** — never from a report taken on faith.

---

## Quick Checklist (paste-friendly)

**Session start:**
- [ ] message says `Session: NEW` and this session has done no other task? If not → STOP, ask for a new session
- [ ] `git fetch origin --prune`
- [ ] verify every milestone-claimed hash exists on origin (`git cat-file -t`) and, for merged tasks, is on `main`
- [ ] if any claimed hash is missing → STOP, flag, don't rebuild blindly

**Each task:**
- [ ] new branch from `origin/main`, one task per branch
- [ ] `gate/run fast` until green (stop after 5 red runs and report)
- [ ] push; open a pull request with the gate table
- [ ] `main` moved? merge it in — no rebase, no force-push
- [ ] never merge; Samy merges

**Session end:**
- [ ] `git push origin <task-branch>` — confirm the `-> <task-branch>` line
- [ ] if push impossible → say so loudly; work is at risk
- [ ] report: branch, PR number and state, last hash, pushed yes/no
- [ ] milestone boxes stay "reported" until a later fetch shows the merge on `main`

---

## Relationship to Other Modules

- **`12_BUILD_MILESTONES.md`** — completion is defined by this protocol (merged to `main` and re-fetchable), not by local commits.
- **`15_GATE_MASTER_PROMPT.md`** — the gate every pull request must pass, the `main` ruleset, and Stage 3 (working through the gate).
- **`00_MASTER_CONTEXT.md`** — carries a one-line pointer to this module in its phase/working-method framing.
- **"Working With Claude Code" (Project instructions)** — the report/review language rules in §7 extend the peer-collaboration model already described there; this module is the git-persistence half of that same loop.
