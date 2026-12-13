# Changelog

All notable changes to the Datarim framework are documented here. Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Fixed

- `reusable-security-audit.yml` pins `dtolnay/rust-toolchain` to a commit on its `master` branch (`d915a31d3cb6`) and passes `toolchain: stable` as an input. The `stable` branch was regenerated upstream a third time, so its previously pinned tip had become unreachable and zizmor failed with `impostor-commit`. Unlike `stable`, `master` is not regenerated.
- Reusable workflows that take `datarim_ref` (`network-exposure-lint`, `public-surface-lint`, `reusable-security-audit`): first validate step now fails when `datarim_ref` differs from `job.workflow_sha` (the called reusable workflow pin / caller's `uses: …@<sha>`), so Dependabot cannot move the shell alone while the executed linter stays on an older commit (arcanada-workspace#1063). Pinned actionlint 1.7.7 does not model `job.workflow_sha`; the security actionlint runner ignores that false-positive expression diagnostic.
- CI no longer targets GitHub-hosted runners. `node-tests.yml` drops the
  `macos-latest` matrix leg; `bats.yml` removes the opt-in `run_hosted_macos`
  input and the `macos-portability` / `customer-delivery-macos` jobs, and the
  customer-delivery aggregate verifies the Linux inventory only. macOS/BSD
  portability and macOS customer-delivery coverage are **NOT_MEASURED** (no macOS
  self-hosted runner in the fleet). `tests/workflow-self-hosted-runners.bats`
  fails if any workflow `runs-on` lacks `self-hosted`.

## [4.12.9] — 2026-11-17

### Fixed

- Fork refuse on every reusable (`workflow_call`) workflow whose default `runner_labels` are self-hosted (`public-surface-lint`, `network-exposure-lint`, `reusable-security-audit`, `token-health-probe`): job-level `if` skips the job when the caller event is `pull_request` or `pull_request_target` and `pull_request.head.repo.full_name != github.repository`. Callers pinned to `@main` pick this up after merge; callers pinned to a release tag need a patch release.
- Fork refuse on every remaining self-hosted job reachable from `pull_request` in this repository's direct workflows (`bats`, `dev-tools-lint`, `dr-orchestrate-contract`, `framework-gates`, `frontmatter-mirror`, `gate-token-registry-sync`, `node-tests`, `personal-id-lint`, `sanity-dual-copy`, `security`): job-level `if` skips when `pull_request.head.repo.full_name != github.repository`. Existing job conditions are preserved with `AND`.
- `plugins/dr-orchestrate/tests/contract/outbound-redis.bats` V-AC-9 "without redis-cli" case: run `publish_event` under a temp PATH with no `redis-cli` (absolute bash), so the non-zero assertion is hermetic across self-hosted runners that do or do not ship `redis-cli`.

## [4.12.8] — 2026-11-17

### Fixed

- `preflight-caller-contract` checker (and the composite action that runs it): accept `runs-on: [self-hosted, linux, ci-general]` when the job `if` is the exact BATCH-004 PR-skip guard combined with the fork deny (`(github.event_name != 'pull_request' || github.event.pull_request.head.repo.full_name == github.repository) && (…BATCH-004…)`). Self-hosted without that combined `if` is rejected. `ubuntu-latest` remains accepted for this capability-free job (contents:read only; no secrets/services/container) so existing consumers stay valid; arbitrary `runs-on` labels stay rejected. All other contract assertions are unchanged.

## [4.12.7] — 2026-11-17

### Fixed

- Release asset privacy gate: name the failing top-level asset in the redacted error, and generate the CycloneDX SBOM from an extracted release tarball (not the runner workspace) so self-hosted runner paths cannot enter published assets. Version 4.12.6 was tagged but its GitHub release failed at the privacy gate on the first self-hosted run.

## [4.12.6] — 2026-11-17

Version 4.12.5 was tagged but never published as a GitHub release; 4.12.6 includes its changes.

### Fixed

- `preflight-check` composite action: print the report JSON to the job log under `always()` (bounded to 64 KiB) before `upload-artifact`, and set `continue-on-error: true` on the upload step so an artifact-store quota or transport failure cannot fail the action or skip deploy. The check step (`id: run`) remains the sole decider; a fatal finding still fails the action.

## [4.12.5] — 2026-11-17

Moves ordinary CI jobs off GitHub-hosted runners onto the organisation self-hosted pool (`self-hosted`, `linux`, `X64`, `ci-general`), matching the labels already used by `bats.yml`. Reusable workflows that still hard-coded `ubuntu-latest` now take a `runner_labels` input (default `["self-hosted","linux","ci-general"]`), so callers pick up the change only after they pin this release. macOS jobs stay on `macos-latest` because the fleet has no macOS runner.

### Changed

- Every previously `ubuntu-latest` job in this repository's workflows now runs on `[self-hosted, linux, X64, ci-general]`.
- `node-tests.yml` runs its Linux matrix leg on that pool; the macOS leg remains on `macos-latest` (documented exception).
- `public-surface-lint.yml` and `token-health-probe.yml` accept the same `runner_labels` input and default as `network-exposure-lint.yml` / `reusable-security-audit.yml` (callers pick this up only after pinning this release).
- CI install helpers no longer rely on passwordless `sudo`, host `pipx`, or writes under `/usr/local/bin`: bats/shellcheck/binaries and Python tools install into `$RUNNER_TEMP` (or a job-local venv) so jobs pass on the organisation self-hosted pool.
- Workflow-executed install/scan helpers no longer use fixed names under `/tmp` (gitleaks, actionlint, trufflehog, osv-scanner, yq, cosign, syft, dr-orchestrate CI state); they use `$RUNNER_TEMP` or `mktemp` directories, including the gitleaks SARIF upload path.
- Customer-delivery root-execution coverage is visible on the general pool: the root probe is a dedicated bats test that `skip`s when passwordless sudo is absent, the `root_writable` mutant reports `NOT_RUN`, each skip is written to `$GITHUB_STEP_SUMMARY` and a per-job skip log, and the aggregate inventory fails when the skip count differs from the declared expectation (`ci-general`: 2; `hosted-with-sudo`: 0). Where sudo is available the probe stays fail-closed as on main.

## [4.12.4] — 2026-11-15

Releases `4.12.0` to `4.12.3` shipped the four reusable workflows (`network-exposure-lint.yml`, `public-surface-lint.yml`, `reusable-security-audit.yml`, `token-health-probe.yml`) in a state that failed in every caller. A reusable workflow runs its steps in the caller's checkout, but those releases invoked `bash .github/scripts/workflow/<helper>.sh`, and that directory exists only in this repository. Every caller job therefore exited with status 127 (`No such file or directory`). The regression entered with #608 and was repaired on `main` by #619, but no release carried the repair, so a caller pinned to any of those four tags kept a broken workflow. Pin the reusable workflows to `4.12.4` or later.

### Fixed

- The four reusable workflows carry their steps inline again, so a caller job no longer depends on any path under this repository's `.github/scripts/`. This is the content of #619, published for the first time in this release.
- A new regression suite, `tests/reusable-workflow-caller-context.bats`, discovers every workflow that declares `workflow_call` from the checked-out files, requires each of them to be free of `.github/scripts/` references in its steps, and runs the extracted `network-exposure-lint.yml` ref-validation step in an empty directory the way a caller does, expecting exit status 0 for a 40-hex ref and a clean refusal (status 1, never 127) for anything else. A fifth reusable workflow added later is covered without editing the suite.
- `reusable-security-audit.yml` pins `dtolnay/rust-toolchain` to the current tip of its `stable` branch (`39008827e6b4`). Upstream regenerated that branch, so the earlier pinned commit was no longer reachable from any ref and zizmor reported `impostor-commit` and `ref-version-mismatch` for it.

## [4.12.3] — 2026-11-10

Version 4.12.2 was tagged but never published: the release workflow authenticates the bump level from a stamp inside the signed tag message, and release tags are protected against update and deletion, so that tag could not carry the stamp and no release was produced. Its changes ship unchanged as part of 4.12.3, and the changelog lists only published versions. The unused `v4.12.2` tag was deleted on 2026-11-11, so no `v4.12.2` ref remains in the repository; the audit record is in `documentation/release-audit/release-4.12.2-not-published.md`.

### Fixed

- A MiniMax project install no longer writes the user's global MiniMax hook enablement state (`~/.minimax/hook-settings/state.json`) when the client was never selected. That file lives outside the project, so only the project's own entry may change, and only when the project has (or had) MiniMax hooks.
- The MiniMax hook wrapper now documents the payload contract measured on mcode 0.7.6: the runtime maps a Claude-style `hookSpecificOutput.permissionDecision: "deny"` to the same internal deny as the top-level `{"decision": "block"}` payload, so both shapes are enforced, and a block without a reason is dropped.
- An internal failure in the Jev hook wrapper is no longer silent. Exit status 2 blocks the call and uses stderr as the reason, any other non-zero status is reported as a hook diagnostic, and a PreToolUse-class event that cannot be evaluated now fails closed instead of silently allowing.
- The MiniMax runtime no longer silently drops the tier effort: the measured `mcode` command line exposes `--model` but no effort flag, so the tier selects the model and the limitation is documented where the effort is computed.
- The coexistence of the host Jev hook and the standalone Human Outcome Reporting hook on one `~/.minimax/hooks.json` is covered by a regression test: both writers keep the entries of the other, in both orders.
- `dev-tools/check-version-consistency.sh` reads the Russian catalogue triplet as the number next to each category word, so an inflected noun form (`32 команды`, `82 навыка`) is compared against disk instead of being reported as a pattern drift, and a stale leading mention can no longer mask a drifted count later in the same line.
- The pages that derive their catalogue counts are paired with a literal-count check, so a hardcoded catalogue size next to a category word now fails the gate, and the exact number of cross-root surfaces is asserted again.
- The Redis-free guard on the exact fleet audit-log trim accepts every quoting of the approximate form (`MAXLEN ~`, `MAXLEN "~"`, `MAXLEN '~'`), ignores comment prose and pins the exact form, so an approximate trim can no longer return unnoticed.
- The `4.12.0` changelog section lists all sixteen pull requests that shipped in that release, with the release-body titles verbatim.


## [4.12.1] — 2026-11-10

### Fixed

- The changelog lists only published versions: the `4.11.0` section is folded into `4.12.0`. Version 4.11.0 was never tagged or published, so its open-PR budget floor changes ship as part of 4.12.0, and `README.md` names that floor in the "New in 4.12.0" paragraph so the release note matches what the release contains. The `4.10.0` section date now reads `2026-11-03`, the day the annotated tag was created and the GitHub release was published.
- `dev-tools/check-version-consistency.sh` reads the workspace wrappers in both release phrasings (`Текущая версия:` and `Текущий стабильный релиз:`) instead of reporting a pattern drift on an aligned workspace, and it checks the datarim.club surfaces the way the site builds them: `pages/about.php` and `pages/home.php` must derive the catalogue counts at render time, and the hero copy is verified as one agents/commands/skills triplet. Before this, the gate failed on every full-workspace checkout and could not see a real count drift.
- `dev-tools/check-repo-site-sync.sh` enumerates nested skill artefacts (`skills/fleet/l1-basic/SKILL.md` publishes as `fleet-l1-basic`), counts plugin commands (`plugins/<id>/commands/`) as part of the command namespace, and reads the flag corpus from the framework `scripts/` implementation surface. Five orphan skill pages, one plugin command citation and one implemented flag were reported as drift while they were accurate.
- Regression coverage for both repaired gates: the version-consistency suite proves the workspace phrasing, the site triplet and the derivation check; the repo↔site suite proves the nested skill artefact, the plugin command and the implemented flag, and keeps the orphan, stale-token and unknown-flag cases failing.
- The standalone Human Outcome Reporting skill documents its own installation surface, which was undocumented: `python3 scripts/human_reporting_install.py install --agents <list>`, the accepted `--agents` subset (`antigravity,claude,codex,cursor,minimax`), and the `check` / `uninstall` commands.
- `plugins/dr-orchestrate/scripts/fleet_audit_trim.sh` trims the fleet audit-log stream exactly to `--max-len`. The trim used the approximate form (`XTRIM ... MAXLEN "~"`), which only removes whole macro nodes, so the stream kept far more entries than requested — on a short stream it kept every entry and the documented contract silently did not hold.

## [4.12.0] — 2026-11-09

### Added

- MiniMax Code (`minimax`, binary `mcode`, alias `mcode`→`minimax`) is now a first-class supported client across Datarim project installation (`install.sh` / `update.sh` `--client minimax` or `--client mcode`), Jev project and host hooks (`.minimax/hooks.json` and `~/.minimax/hooks.json` for `UserPromptSubmit`, `PreToolUse` and `PostToolUse`, Claude nested shape with top-level `enabled: true`), Jev launchers (`jevminimax`, `jev --agent=minimax`), the Jev control-plane runtime (`MiniMaxRuntime`), and standalone Human Outcome Reporting (`human_reporting_install.py --agents minimax`). MiniMax has no markdown commands loader, so `/dr-*` commands are delivered as skills under `.minimax/skills/`.
- Open-PR budget floor: `dev-tools/check-open-pr-budget.sh` PreToolUse guard (structural `gh … pr create` only; fail-closed when `gh` cannot measure; config `~/.claude/local/config/pr-budget.conf`, defaults feature=1 / total=2 / integration_prefixes=`integration/` `batch/`) with regression `dev-tools/tests/check-open-pr-budget.bats`.
- Developer and architect agents now carry a PR-budget obligation; `finishing-a-development-branch` Option 2 gains Step 0 (PR budget gate) and a Quick Reference column for budget accounting. Documented as AGENTS.md **S10-pr-budget**.

### Fixed

- The MiniMax hook wrapper now emits the runtime's native refusal contract: a denied or review-requested tool call is printed as `{"decision": "block", "reason": "..."}` and the hook exits with status `2`. MiniMax Code parses but does not enforce the Claude-style `hookSpecificOutput.permissionDecision`, so the previous payload left the deterministic safety floor advisory on MiniMax. Advisory context keeps travelling through `hookSpecificOutput.additionalContext`, which the runtime delivers to the model on `PreToolUse`, `UserPromptSubmit` and `PostToolUse`.

### Changed

- Client surface prose and install defaults now describe five clients (Claude Code, Codex, Cursor, Antigravity, MiniMax) instead of four.
- The `4.11.0` section is folded into this release. Version 4.11.0 was never tagged or published, so its open-PR budget floor changes ship as part of 4.12.0 and the changelog lists only published versions.

### Release contents

The published `v4.12.0` release body enumerates every pull request that shipped in this version. The sections above describe the headline changes; the complete contents, with the release-body titles verbatim, are:

```text
#579  docs: publish UI/DX evidence summary schema
#585  D5: Add opt-in agent frontmatter validation summary
#591  D5: privacy-safe advisory and findings summaries
#598  feat: add privacy-safe QA summaries and portable schemas
#599  test: complete portable summary schema verification
#600  fix(snapshot-writer): close publish/cleanup flock race (D5A-T5.1 AC5)
#601  test(testing): red-before-green control for test value cards
#602  Keep unresolved findings open at the iteration cap
#603  feat: open-PR budget PreToolUse gate (BATCH-011)
#604  fix(module-manifest): restore leading-dash and C1 path refusals
#605  fix(preflight): admit exact BATCH-004 contract-job if
#606  ARC-CI batch1: measure, microjob batch, LPT shards, off-runner tag wait
#607  fix(test): stabilize post-Popen mutation kill attribution
#608  fix(ci): clear workflow/Bats SHELL_DYNAMIC NOT_MEASURED closures (f7ac6178)
#610  ARC-CI runner load pilot (cards 07/09/10/11/12)
#612  feat: add MiniMax Code (mcode) as a first-class Datarim client (4.12.0)
```

## [4.10.0] — 2026-11-03

### Added

- Bounded CLI input-manifest workflows now select, verify, hash, compare, merge, inspect conflicts, and format structured or readable diffs.
- Summary tooling now resolves declared schemas, relays declared exit statuses, and aggregates summary rollups. These outputs report supplied data and do not establish that a producer ran or accepted its result.
- QA helpers now report init-task presence and preserve diagnostics for append I/O failures.


## [4.9.0] — 2026-10-29

### Added

- Google Antigravity (`antigravity`, short alias `agy`) is now a first-class supported client across Datarim project installation (`install.sh` / `update.sh` `--client antigravity` or `--client agy`), Jev project and host hooks (`.agents/hooks.json` and `~/.gemini/config/hooks.json` for `PreInvocation`, `PreToolUse` and `PostToolUse`), Jev launchers (`jevagy`, `jevantigravity`, `jev --agent=antigravity`), the Jev control-plane runtime (`AntigravityRuntime`), and standalone Human Outcome Reporting (`human_reporting_install.py --agents antigravity`).

### Changed

- `/dr-qa` and `/dr-compliance` now enforce an Exhaustive Single-Pass Audit and Single-Iteration Batch Remediation contract: neither stage short-circuits on the first failing layer, gate, expectation, or test/lint error (except Step 0 provenance failures), both aggregate 100% of findings across all layers and checklist steps into a single Consolidated Remediation Batch, and `/dr-do` (including under `/dr-auto`) resolves and locally re-verifies the entire batch in one rework iteration instead of looping one discrepancy at a time.

## [4.8.1] — 2026-10-26

### Fixed

- Team-neutral updates of legacy managed installations refuse root instruction edits before mutation. After an owner removes the old managed block or link, the updater releases ownership without rewriting the root file. The local Git exclude migration checks prospective visibility and preserves adjacent project blocks.
- Release privacy checks now bind each protected overlay copy to the repository owner's custodian-held inventory revision before scanning. CI reports only an opaque revision fingerprint and no longer logs the private overlay's pattern count.

## [4.8.0] — 2026-10-26

### Added

- Opt-in `--team-neutral` installation scopes Datarim instructions to `datarim/` and exposes project-owned configuration and local extensions without changing a new project's root instructions. Conflicting Git ignore rules or tracked private Datarim state are refused.
- `delivery.reports` configures a project-relative shared location for QA and compliance reports. The final working report is copied and checked byte-for-byte; an absent key keeps the previous private-report behavior with an advisory.
- Project-native closure checklists, project-declared instruction/document validators, convention-store sweeps, and an optional fresh-context archive audit record missing checks explicitly.

### Changed

- QA requires evidence for both the reported failing path and the ordinary successful path before calling a claimed fix verified. Configured human-report delivery must verify before a passing stage result is emitted.

### Fixed

- Task-ID reservation adds an exclusive owner-file claim after directory creation. A second caller cannot receive the same ID if concurrent directory creation reports success to both; an adversarial concurrent test reproduces the former duplicate and checks the guarded result.
- Context-window transaction locks also require exclusive owner-file creation before entering a critical section. A concurrent test forces two successful directory-creation results and verifies that only one caller acquires the lock.


## [4.7.0] — 2026-10-25

### Added

- Autonomous evolution decisions now run after passing compliance in `/dr-auto` and `/dr-orchestrate`, with Class B PRD and independent blind-review gates, per-proposal logging, local-only consumer routing, and an opt-out.
- Proposal 1: QA PASS now requires live-evidence, charter-coverage, and verdict gates at the verdict point; a blocked frontmatter cannot certify PASS.
- Proposal 2: `/dr-auto` QA stage summaries name all three QA-side gates and their evidence.
- Proposal 3: `/dr-do` loads unique-violation domain-normalization guidance before a merge request when database errors are mapped to domain results.
- Proposal 4: compliance uses merged pull-request touched-file lists for already-merged dual-repo changes.
- Proposal 5: superseding acceptance contracts require a current-version QA charter before PASS.
- Proposal 6: QA run directories require disposition of every retained FAIL line, with failing-case or recorded-response replay evidence.
- Proposal 7: acceptance-case environments state protected invariants and contemporaneous guards.
- Proposal 8: clean deferral scans always print a PASS marker with touched-set source and size.
- Proposal 9: reflection freshness resolves the newest versioned compliance report.

- `/dr-finalize` coordinates archive, delivery, ledger-bounded cleanup, configured tracker completion, and a final report. `autonomy.finalize` opts `/dr-auto` and `/dr-orchestrate` into finalization at project or user scope.
- Consumer projects can track `datarim/local/` overrides for skills, commands, agents, templates, and dev-tools. Install/update composes them into the runtime and client adapters, reports upstream base drift, and refuses direct runtime edits before replacement.
- Finalization ownership is recorded at resource creation by an atomic, deduplicating helper in interactive and autonomous stages. Worktree cleanup verifies exact ledger ownership and a clean registered worktree before removal.

- A safety-floor denial appends one `safety_floor_deny` ledger event with a scrubbed command and the deny reason. The command stays denied when the append fails. The reason categories are listed in `plugins/dr-jev-control/docs/safety-floor-categories.md` and checked against the strings `destructive_reason` returns.

### Fixed

- The unprivileged CI socat bootstrap accepts the hash-pinned Ubuntu 26.04 archive package as well as the existing Ubuntu 24.04 package. When the extracted binary cannot load `libwrap.so.0`, the installer adds the matching hash-pinned libwrap0 in the private prefix. `ubuntu-latest` now runs 26.04, and the previous 24.04-only fixture stopped the bats shards before any suite ran. Other distros, a bad digest, and a binary that still cannot load still fail closed.

## [4.6.1] — 2026-10-22

### Changed

- When a test-tier run informs a production-impact prediction, the test-environment gate requires a bounded, read-only comparison of relevant settings on both tiers. It excludes secret values and voids the prediction when the comparison cannot be made safely.
- When an acceptance contract is superseded, compliance and `/dr-qa` require every case text to be compared and changed cases with material semantic differences to be recorded in Return-to-Source.

## [4.6.0] — 2026-10-20

### Changed

- L3/L4 tasks are checked for a PRD or an operator-stated waiver before implementation starts. `/dr-do` Step 5.8 and `/dr-auto` run `spec-graph-gate.sh --stage do` before the first do dispatch and route to `/dr-prd` on `required PRD missing`. Previously the missing PRD surfaced only at compliance. Under `/dr-auto` the `/dr-init` waiver prompt resolves to `/dr-prd` unless the operator stated a waiver for the task, and the agent never records a waiver itself.
- The acceptance-case guidance asks for outcomes that stay observable after every planned step of the task. When a later step removes the observed mechanism, the case names the observation after that removal.

### Added

- `check-expectations-checklist.sh --task` emits the advisory `linked-ac-not-vac-token` for a `linked_ac` value that is neither `V-AC-N` nor the no-link dash. The spec graph reads such a value as no link. The advisory reports it while the expectations file can still be edited without invalidating recorded evidence.

## [4.5.0] — 2026-10-19

### Added

- Live evidence binds verification attempts to declared input manifests. Superseded attempts remain recorded, and a selected attempt cannot pass when its inputs have drifted.
- `/dr-verify` validates self-verification finding records and their resolution states through the live command path; unresolved findings remain unresolved at the iteration cap.
- `/dr-qa` adds a QA-charter template and coverage checker alongside plan-completion validation. The test-value-card template and semantic checker run through the existing framework gate; test-environment checks remain a separate `/dr-qa` subcheck.
- `/dr-design` records applicable UI states and journey plans, while `/dr-qa` reviews applicable UI and developer journeys with source-bound evidence. Rubric scores remain review aids, not measured user outcomes.

### Fixed

- Corrected compliance reports are revalidated against their actual reserved report path before status is updated; unresolved results remain blocked.
- Release classification accepts only signed, verified tags whose targets are ancestors of protected `main`, and the release job verifies the tag again before publication.
- The CI `jsonschema` installer is pinned to the canonical PyPI wheel and its verified digest.

### Changed

- Maintainer release guidance now specifies source and archive privacy-evidence requirements, including inventory revision, effective period and coverage binding. This documents the required process; it does not assert privacy clearance or runtime acceptance.

## [4.4.0] — 2026-10-18

### Added

- Product Discovery now includes a Decision Record method and strategist scope modes. New DecisionRecord v2 records keep evidence acceptance, business outcome, recommendation, and action authority separate; a strategist GO does not grant execution authority. Existing v1 records remain readable, and the strict reader rejects v2 GO records without counterevidence.

### Fixed

- `/dr-auto` now carries delegated reflection proposals into its single operator summary, preserving pending, held, applied, and rejected states. Missing reflection evidence is reported as unmeasured, and applied status requires an evolution record or equivalent evidence; this source contract does not claim live chat delivery.
- Mutating `/dr-quick` records and reports a learning signal only when it corrects and verifies a concrete mistake or logic mismatch. Class A signals remain pending with the existing approval question; Class B signals remain held for the required contract/PRD update, and unresolved classes stay unresolved. Read-only lookups and ordinary quick tasks retain the light path; applied status requires actual application evidence. Evolution trigger guidance now names `/dr-compliance` as primary and `/dr-archive` as the freshness fallback.

## [4.3.7] — 2026-10-06

### Fixed

- Human Outcome Reporting keeps ordinary human-facing prose in the selected reply language before and after tools; reusable notes and documents retain their independent artifact language. An explicit document-language request changes only that artifact, and a reply-language request changes only reply prose.
- Reporting regression checks with literal English labels select English explicitly rather than depending on the developer account's personal preferences. Production preference precedence and multilingual behavior remain unchanged.
- The integrity manifest records the updated reporting installer.

### Added

- Claude Code installs owned synchronous `PostToolUse` and `PostToolUseFailure` callbacks using the same preference resolver as startup and prompt submission. They add current language context without modifying tool outputs, permissions or decisions. Foreign hooks, native settings and safety integrations remain preserved through update and uninstall.
- Post-tool payload parsing is bounded to 1 MiB; startup and prompt parsing retain the 64 KiB bound. Invalid, duplicate or oversized metadata produces an unresolved-preference notice without promoting payload text or inventing a default.

Standalone Human Outcome Reporting patch version: **0.3.3**. Context delivery is guidance, not a guarantee of generated language. Failed-tool callbacks do not cover permission denials, pre-execution validation failures or cancellations; disabled or unsupported hooks can leave a continuation without fresh context. Codex and Cursor retain their supported startup integrations.

## [4.3.6] — 2026-10-06

### Fixed

- The source-history deadline regression now measures history entry through terminal emission, excluding earlier validation work that has its own global deadline. The existing four-second ceiling, exact refusal output and exit checks remain unchanged.
- Short cumulative delays across multiple real Git calls and an invocation counter make the regression distinguish one shared history deadline from a deadline incorrectly reset for each subprocess. Production validation, trust checks and cleanup behavior remain unchanged.

This successor includes the single-request HTTP connection lifecycle, UTF-8 response byte lengths and portable permission checks introduced in 4.3.5. Historical signed releases and their verification records remain separate.

## [4.3.5] — 2026-10-06

### Fixed

- The single-request orchestrator HTTP router now sends exactly one `Connection: close` header on every final response, including successful HTTP/1.1 requests, OPTIONS preflights and errors. Handler persistence hints cannot contradict the connection lifecycle; normalized CRLF framing preserves other response headers and payloads.
- UTF-8 response lengths count bytes within the response emitter, without changing the request parser's locale.
- The version-accountability permission regressions use GNU or BSD `stat` syntax while retaining their strict mode 0600 and mode 0700 checks.
- A real listener regression exercises repeated successful POSTs through a persistence-capable client without forcing close in client requests. The existing Schemathesis contract, checks and examples remain unchanged.

## [4.3.4] — 2026-10-06

### Fixed

- Private-only project language preferences now anchor their own project below a framework ancestor. Child resolution and local configuration writes preserve that boundary; invalid private markers fail closed instead of selecting an ancestor. Existing regular symlink reads remain compatible, while configuration writes through symlinks remain refused.
- Generated reporting callbacks compile the current installed preference helper source directly, bypassing preexisting Python bytecode caches without creating new cache files. Existing unowned caches are preserved.

### Added

- Claude Code standalone reporting installs an owned synchronous `UserPromptSubmit` callback that refreshes independent reply and artifact preferences before each submitted prompt. Its short trusted reminder classifies ordinary progress and tool narration as reply prose and reusable notes and document excerpts as artifact prose. Existing startup policy, explicit language requests, native authority and unrelated hooks remain preserved.
- Installer and check receipts leave callback activation and native model behavior unmeasured. Context refresh does not run on every tool continuation or guarantee every generated message follows the selected language. Codex and Cursor retain their supported startup integrations.

Standalone Human Outcome Reporting patch version: **0.3.2**. Existing ownership metadata migrates additively; removal restores the owned integration while preserving later foreign edits.

## [4.3.3] — 2026-10-05

### Fixed

- **macOS strategist validation** now reads identity from the actual opened file descriptor, preserving ownership, permissions and replacement checks instead of comparing BSD virtual descriptor metadata.

- Expectations, specification lint, trace, automatic stage validation and the deterministic verification floor use one shared resolver for the PRD and dedicated plan selected in the task description. Task-bound versioned documents are checked directly; a stale unversioned copy cannot hide errors in the selected revision. Missing pointers retain legacy filenames, and lightweight tasks retain their embedded-plan workflow.
- Explicit selection rejects missing or cross-task files, ambiguous identities, malformed flat descriptor fields and symlinks within the selected state boundary. Caller-selected host path aliases are normalized to a physical root. Whole-string task validation rejects multiline input before constructing artifact paths; quoted descriptor scalars must have a genuine closing delimiter.

### Added

- Official Datarim brand masters for light and dark wordmarks and the square icon, preserved byte-for-byte with optimized PNG/WebP derivatives. README theme selection, brand usage guidance and website identity use the same supplied artwork.

## [4.3.2] — 2026-10-04

### Fixed

- Standalone Codex and Claude Code installation adds supported synchronous SessionStart callbacks that resolve independent reply and artifact preferences before the first human text. Configuration changes are read on each start or resume without reinstalling; explicit task language and native policy keep precedence. Cursor retains its native startup integration.
- Startup callbacks accept bounded native JSON metadata and the supplied working directory, never transcript or prompt prose. Malformed input and configuration errors disclose unresolved preferences without injecting diagnostics or claiming a fallback. Existing lifecycle and safety hooks, foreign group indices and Codex trust state are preserved through installation, update and reversal. New Codex definitions require native hook review; installation and file checks explicitly leave activation and actual first-message behavior unmeasured.
- Reusable notes, documents and excerpts authored inside a reply use artifact language for generated prose and examples. The surrounding explanation uses reply language; unrequested translated examples are not added to the artifact. Explicit bilingual or translation requests, verbatim input, code and protocol identifiers retain their exceptions.

## [4.3.1] — 2026-10-04

### Fixed

- Historical English expectations labels now pass the structural validator and retain their spec-graph edges through one shared normalization helper. Known labels include `Operator expectations`, `Status history`, `Current status`, `How to verify (success criterion)` and `Related AC from PRD`; canonical ASCII keys, Russian legacy labels and localized Expectations markers remain supported.
- Every acceptance-criterion reference on a wish is checked, including comma-separated links. Wishes appended under `Append-log (operator amendments)` and `PRD append-merge` receive the same structural and status checks as the original checklist. Missing or invalid statuses, empty histories, unresolved links and partial wishes without an authorized override still block their applicable gates.

## [4.3.0] — 2026-10-04

### Added

- Independent reply and generated artifact language preferences, both defaulting to English. Personal XDG configuration, shared project defaults and private overrides resolve through one portable helper, including standalone reporting without framework activation. Explicit task requests and native authority remain intact; configuration never infers language from a country, hostname or the latest message.
- Language configuration how-to, precedence reference and tutorial, linked from README, INSTALL and standalone reporting. The configuration template distinguishes private and shared scopes; changing preferences requires no reinstall.
- Human Outcome Reporting 0.3.0 presentation catalogs for English, Russian, French, Arabic and Japanese. Missing catalogs disclose English label fallback; caller prose, original briefs, code and machine values remain unchanged. Human report stdout follows replies; saved documents pass their artifact language explicitly.

### Changed

- Commands, agents, templates, next-step blocks and delegated work use resolved reply/artifact languages. New expectations use stable English field identifiers and language-neutral presentation markers; legacy Russian records remain readable. The optional Stop hook accepts translated headings without dropping structural checks.
- Website delivery evidence uses the complete mobile/desktop and light/dark matrix for every signed, declared locale. Existing Russian/English receipts retain their eight-cell schema checks; other languages receive the same mandatory semantic matrix checks.
- Native reporting installation preserves existing personal language settings and reads preferences through supported agent surfaces. Cursor resolves the allowlisted workspace root at session start; ambiguous workspaces and configuration errors are disclosed.

### Fixed

- Configuration diagnostics cannot promote repository-controlled exception text into Cursor's instruction context. Bounded JSON nesting retains valid diagnostics on supported Python versions; duplicate-key errors never echo untrusted keys.
- Preference writes use no-follow, descriptor-anchored reads and atomic replacement, preventing symlink or directory substitution from redirecting writes. Independent adversarial reproductions have permanent regression controls.
- Standalone archives include the preference resolver, presentation engine and every shipped catalog. The reporting CI gate includes preference-resolution tests alongside renderer and installer tests.
- Local pre-commit ShellCheck uses the documented native executable, removing its Docker dependency. Local and CI Bandit scans share the same threshold and exclude only the intentional unsafe control; mandatory unsafe and clean canaries verify detection while retaining clean-fixture product coverage.
- Exact CI shard inventories include every new locale-schema case and full signed French/Arabic delivery test. Missing, extra and duplicate locale evidence fails after a passing baseline and valid re-signing, without changing production deadlines or admission rules.

## [4.2.3] — 2026-10-04

### Fixed

- Targeted post-Popen delivery tests dispatch before unrelated OpenSSL fixture startup. Each callsite proves a passing positive baseline before applying an independently attributed mutation. The regression adds a controlled delay to the unrelated fixture; missing markers, invalid setup, timeouts and syntax errors cannot count as a successful mutant kill. Full readiness and stale-PID controls remain separate, with unchanged production deadlines and test inventory.
- Source comments, historical examples and changelog entries now describe reusable lessons without actual private project, infrastructure or personal provenance. The unused consumer-specific projection checker and its always-skipped job are removed; all required branch-protection checks remain unchanged.
- History-bootstrap release notes link to the current tagged changelog instead of generating comparison links to tags scheduled for retirement. Ordinary releases retain automatic notes.
- Consolidate the duplicated historical changelog entry without removing its release information.

### Changed

- The final history transition preserves the exact reviewed preparation tree in one signed root commit on `main`. Superseded public branches, tags and release downloads are retired only after exact-root CI and downloaded successor assets pass verification. Repository identity and protections remain intact; managed pull-request refs, forks and cached copies may retain older objects.
- Update and verification instructions target 4.2.3. Human Outcome Reporting 0.2.3 keeps ordinary word and number spacing while preserving literal identifiers, with independent installation available for projects that do not use the framework.

## [4.2.2] — 2026-10-03 (signed candidate; not released)

The signed candidate failed its actual root CI and did not become a stable GitHub
release. Consumer installations were not updated from it. Version 4.2.3 corrects
the fixture and additional source-provenance findings before successor rollout.

### Fixed

- Human Outcome Reporting 0.2.3 explicitly preserves natural spaces in prose. Advisory checks identify obvious joined words, dates, counts and units outside literal identifiers and code, without silently changing canonical names or acceptance records.
- Prose-spacing checks use disjoint schema-token components so repetitive identifier-shaped input does not cause excessive backtracking. Real CLI controls verify bounded processing without rewriting the input.
- Deadline mutation fixtures wait for an observed pending signal instead of assuming that a fixed sleep created one. An invalid fixture cannot count as detection of a deliberately removed safety check.
- Release preparation and signed release verification support an explicitly declared transition to a parentless `main`. The bootstrap verifies that the new root has the exact tested preparation tree and classifies the genuine preparation changes against the previous signed release. Ordinary signature, exact-main and version checks remain required.

### Changed

- Prepared a signed parentless `main` and the guarded retirement procedure. The candidate did not pass exact-root CI, so old public branches, tags and release downloads were retained. The verified 4.2.3 successor completes that transition; GitHub-managed pull-request refs, forks and cached copies are outside its erasure scope.
- Installation and update instructions distinguish clean clones from old histories, retain project-specific changes, and verify the successor release before updating consumers.

## [4.2.1] — 2026-10-03

### Fixed

- Replace a remaining private consumer identity in a negative preflight test with a generic unregistered example. The reporting skill, command semantics and artifact inventory are unchanged. This corrects the current release source; historical Git objects and older uploaded archives require a separate migration.

## [4.2.0] — 2026-10-03

### Added

- Human Outcome Reporting: one communication policy for all commands and delegated human-facing results, available as a standalone Agent Skill for Claude Code, Codex and Cursor. Reports explain the original need, user-visible outcome, acceptance evidence, delivery state and open conditions. Ordinary answers and exact machine protocols keep their requested format.
- `/dr-explain` re-explains a result or scoped project term from authorized sources without changing code, running tests, deploying or treating understanding as acceptance.
- Offline report schemas, traceability and freshness checks, source snapshots, truthful partial-result rendering, and reproducible portable archives.
- Reversible standalone host installation, report template, and graph connections between commands, agents, skills and templates.

### Changed

- Public documentation leads with orchestration, autonomous execution, `/dr-quick` for small tasks and JEV classification. Internal consumer identities, private service addresses and personal contacts are replaced with generic examples. The immutable preflight consumer registry now contains a generic sample; existing callers pinned to an earlier action commit retain their binding, and real consumers need a private immutable registry overlay before adopting this revision. The unused billing stub uses generic option names.
- Release admission requires evidence bound to the exact clean source, a verified signed tag and a confirmed push of that tag alone. Scalar verdict overrides and fabricated registry/smoke defaults are rejected; existing automation must migrate to executable evidence probes documented in the release playbook.
- Reporting 0.2.2 rejects terminal and bidirectional control characters that could hide or visually distort acceptance results.
- `human-summary` is a compatibility adapter to the reporting policy. QA, compliance and archive retain their four familiar sections, with no word cap that could hide unmet conditions. A successful stage verdict does not imply product delivery.
- Installation guides, command/skill catalogs and generated maps cover the new reporting and explanation artifacts. The release workflow distributes the standalone ZIP alongside the signed framework source.


## [4.1.0] — 2026-09-30

### Changed

- The project installer never creates `CLAUDE.md`: Claude Code reads `AGENTS.md` natively (measured on Claude Code
  2.1.285, from the repository root and from subdirectories), so the symlink adapter is obsolete. `--claude-import`
  and `--no-claude-import` are deprecated: they are still accepted, print a notice on stderr and do nothing, so
  existing command lines and pinned scripts keep working. The install questions drop the `CLAUDE.md` link question
  (five questions are asked interactively; the printed list keeps six numbered items with the release choice), and
  the refusal text, the flag table, `INSTALL.md` and the report block no longer mention the link. An update or
  uninstall removes only a `CLAUDE.md` symlink that an older release recorded as its own; any other `CLAUDE.md` is
  never touched.
- `dev-tools/check-skill-frontmatter.sh` now fails on a `CLAUDE.md` in any form: file, symlink, dangling link, any
  letter case, any depth (only `.git` is skipped). Live references in workflow comments, the `dev-tools-lint.yml`
  path filter, the doc-coverage fixture (renamed to `test-command-doc-coverage-agents.yml`) and the release-process
  playbook now name `AGENTS.md`.

## [4.0.5] — 2026-09-25

### Fixed

- `dr-orchestrate` on macOS: the open-file identity check compared the file with `stat -L /dev/fd/N`, which on BSD
  reports the devfs device instead of the file's own, so every context-window setup and every audit append failed
  closed ("requires both explicit trust flags", "append path changed during open"). The descriptor is now read with
  fstat. The audit ledger no longer requires util-linux `flock`, which macOS does not ship; without it the same
  flock(2) lock is taken through perl. A context-window test that failed before closing its tmux session no longer
  leaves the session running, and its profile-tamper step no longer uses GNU-only `sed -i`. On macOS this turns 49 of
  the plugin's 92 failing tests green; the remaining 43 depend on GNU `realpath -m` and on `flock` in the resolver
  and learned-rules store, and are unchanged. Linux behaviour is unchanged.

## [4.0.4] — 2026-09-25

### Fixed

- The report lines after an install or update are now printed inside a fenced block, led by "Copy the
  block below into your reply to the user unchanged (you may add your own text after it):". An agent had
  paraphrased the unfenced "verbatim" lines, dropping half of the shell-startup line and the packaged-skills
  line. The shell-startup line now names the variables first ("never in .zshrc/.bashrc: JEV_* or DATARIM_*
  variables (e.g. JEV_PERMISSIONS) or the key; ..."). When the project has an `AGENTS.md`, the block now
  says "AGENTS.md is not modified by the installer", or "AGENTS.md is not modified; CLAUDE.md links to it"
  when `CLAUDE.md` is linked to it. The same agent had guessed what happened to `AGENTS.md`.

## [4.0.3] — 2026-09-25

### Fixed

- A refused install that carried answer flags without a valid token now lists them right after its opening
  lines: "Ignored (not yet the user's answers): …", built from the flags actually given, so an agent sees
  that its pre-filled answers did not count.
- The report block now opens with "Include these lines in your report to the user, verbatim:". The
  permission line is shorter, so its path survives a summary: `permission mode: <mode> — <path to
  FULL_PERMISSIONS> (present = full, absent = ask; change with jev permissions full|ask)`. When Codex or
  Cursor is a client, one line adds that `.agents/skills/dr-*` / `.cursor/skills/dr-*` are the `/dr-*`
  commands packaged for them, not extra framework skills.
- The installer's own output now carries the rules an agent needs, because it is the one text that reaches
  an agent unsummarized. In a live run the agent asked the user from the README before running the
  installer, dropped two questions and recommended answers. After getting the token it reran without asking
  the rest. It never read `INSTALL.md`, so its report missed the shell-startup warning and named the wrong
  file for the permission mode.
  - The refusal now says, right after its STOP sentence, to relay the questions word for word with their
    defaults, not to recommend an answer, to ask every question the user has not answered even if the
    agent already asked something, and to reply in the user's language. After the questions it adds "The
    user's answers must cover all six questions."
  - After every successful install or update the installer prints a block led by "Include these lines in
    your report to the user:". It gives the permission mode and the exact switch file that stores it, and
    the key path with the note that the Jev floor works without a key (paste it with an editor, never with
    echo/printf). It warns never to put the key or any `JEV_*` / `DATARIM_*` variable in `.zshrc` /
    `.bashrc`, and when Codex is a client with Jev, it says how to accept its hooks.
  - The README Install block and `INSTALL.md` step 1 now say: run `./install.sh --project <path>` with no
    answer flags first, and ask the user nothing before that run.
- `jev doctor --agent=<client>` reports `native_agents_live` for every registered client whenever more than
  one is registered, not only for the one requested. A report showing `hook_clients [claude, codex]` next to
  only `claude: live` had been read as "live for both". A client with no deliveries shows "no deliveries
  yet".

- **Scripted fresh installs now take two steps: run the installer once, then again with the answers token
  that first run printed.** An agent skipped `INSTALL.md` and read the answer → flag table inside
  `scripts/project_install.py`. It chose the answers itself and passed every flag on its first run, so the
  refusal that asks the user never fired. A fresh install run without a terminal now also needs
  `--answers <token>`. Only the refusal prints the token. It is stored in the project's git directory, or
  in the user's state directory outside git, and never in the working tree. It is valid for 60 minutes,
  for that project only, and used up by a successful install; each refusal issues a new token that
  replaces any earlier one. Pipelines with fixed, reviewed answers capture the token from the first run's
  output and pass it to the second (`INSTALL.md`, "Scripted installs (CI)"). Updates are unaffected.
- The scripted path no longer uses an environment switch. For a short time `main` (never a release) had
  one that skipped the token when every answer flag was given. An agent found it by reading the installer
  source, and an agent that used it would have skipped the user. It is removed, so every fresh install
  without a terminal goes through the token.
- The refusal checks the project it is about to install into. Without an `AGENTS.md` it offers no
  `CLAUDE.md` link: the sub-question and its `--claude-import` row are replaced by "(CLAUDE.md link: not
  offered, the project has no AGENTS.md)", and the terminal path says the same. `--claude-import` on a
  project without an `AGENTS.md` now fails before the answers gate, so it neither consumes nor issues a
  token and writes nothing.
- `INSTALL.md`, agent section: read the installer source in the `SOURCE` clone and do not download copies
  of it elsewhere. The report to the user also says never to put the key, or any `JEV_*` / `DATARIM_*`
  variable, in shell startup files (`.zshrc`, `.bashrc`), but to set them per shell or per launch.
- At a terminal, a fresh install with answers missing now asks each question in turn, with Enter taking the
  default, and needs no token.
- `--permissions ask|full` is now an installer answer. A fresh install requires it, a terminal install asks
  for it, and an update keeps the current mode. It sets the same switch as `jev permissions`, for the
  project or the host scope. Every install and update prints `permission mode: <mode> (change with
  `jev permissions full|ask`)`. The permission-mode entry above describes the earlier state, when the mode
  was set only after the install.
- The refusal and its rerun line are built at run time: no source constant or doc holds a rerun command or a
  token. The "defaults" row left the flag table; the defaults now follow the questions, "only when the user
  said 'defaults'". The questions constant in the source opens with a comment telling a reading agent to
  run the installer and relay its questions.
- INSTALL.md: the permission-mode question comes third, as in the installer's own list. It is applied after the install rather than by an installer flag, so an agent that asked the questions itself used to skip it. The agent's report now names the permission mode, and the update step is `./update.sh --project <path>` with no flags, because the choices are remembered. The environment table says its variables are set per shell or per launch, never in a shell startup file, where `JEV_PERMISSIONS=full` would turn off permission prompts for every launch.
- Every question in the installer's refusal now states its default, the same as the `INSTALL.md` table:
  Jev none; clients, the ones installed on the machine (still named explicitly in `--client`); the
  `CLAUDE.md` link, yes when there is none; permission mode ask; `--init` yes; `--expose-skills` no;
  latest release tag. A new "defaults" row in the answer → flag table (and in `INSTALL.md`) includes
  `--init`, which an agent answering "defaults" had left out. A test keeps the refusal text and
  `INSTALL.md` in agreement.
- `jev <word>` with one unknown bare word (no spaces, not a subcommand, not an existing file) is refused
  with "unknown subcommand '<word>'; subcommands: …". It used to start a client session with that word as
  the prompt: `jev status --agent=claude` opened a nested Claude session. Sentences, subcommands, a file
  given as the task, and client arguments after `--` work as before.

## [4.0.2] — 2026-09-24

### Fixed

- **A fresh install now also requires `--client`.** This tightens the 4.0.0 rule. A fresh project
  install needs both a Jev answer (`--with-jev` or `--without-jev`) and an explicit `--client` list.
  Without either, it exits `2` before writing anything (not even its lock file), and `--dry-run` refuses
  the same way. Updates keep the recorded answers and are unaffected. **If you script fresh installs,**
  add `--client claude,codex,cursor` (or the clients you use) next to `--with-jev` / `--without-jev`.
- The refusal is written as a script for an AI agent, because the installer's output is the one text that
  reaches an agent unsummarized. It says to stop, ask the user and wait, and not to choose for them. It
  lists the six questions and states that Jev's safety floor works without any key (an agent had
  reasoned "no key, so --without-jev"). It ends with `Rerun: ./install.sh --project <path> <flags from
  the answers>` and a table mapping each answer to its flag.
- The docs no longer show a complete fresh-install command that already contains the answers. A
  summarizing fetch kept such a line (`INSTALL.md` Option A, as "Non-Interactive Installation") and
  dropped every "ask first" sentence. Everywhere, the install step is now `./install.sh --project
  "$PROJECT"`, which prints the questions and the flags. `INSTALL.md` Options A–C are now an "Answers and
  flags" table. The host Jev installer command sits under a heading saying it applies only to the "host"
  answer. A test fails on any fresh-install command in the docs that carries `--with-jev`,
  `--without-jev` or `--client`.
- In a project install, `jev trust` used to print "Codex already trusts every Jev hook (or has none
  installed)" even when Codex had never reviewed the project hooks and `jev doctor` said `not_measured`.
  It now says "Codex has not reviewed these project hooks yet: open codex in the project and choose
  'Trust all and continue'" and exits `1`.

## [4.0.1] — 2026-09-24

### Fixed

- The Jev question is asked again. A fresh agent still installed without asking: it copied the README
  quick line, which already carried `--without-jev`, so the refusal never fired. No quick command in the
  README, `INSTALL.md` or the getting-started tutorial carries `--with-jev` or `--without-jev` any more.
  Each one runs `install.sh --project … --init`, which stops and asks. The flags appear only in the
  per-choice sections of `INSTALL.md` Step 3, after the questions. A test keeps the quick lines free of
  both flags.
- `--dry-run` on a fresh install without a Jev choice now refuses as well (exit `2`, no plan printed). An
  agent had taken the printed plan as permission to install.
- The questions the installer prints match `INSTALL.md`: Jev, clients, permission mode, `--init`,
  `--expose-skills`, release tag or `main`. They end with "AI agent: put these questions to the user,
  then rerun with their answers."
- An update that drops a client no longer leaves its empty top-level directory (`.cursor/`, `.claude/`,
  `.codex/`, `.agents/`) behind. `installation.json` records the directories the install created
  (`created_dirs`). After an update, and on uninstall, each of those that is now empty is removed. A
  directory that existed before the install, or that holds anything else, stays. Installations recorded
  before this change remove nothing.

## [4.0.0] — 2026-09-24

> Major version because a fresh project install now refuses to run without an explicit Jev choice
> (`--with-jev` or `--without-jev`). Scripted fresh installs must add one of the two flags; updates are unaffected.

### Added

- `INSTALL.md`: one install guide for people and AI agents. It lists the choices to make (Jev: none, per
  project or per host; permission mode; `--expose-skills`; `--init`; nested repositories), the exact
  commands for each, a configuration and secrets table taken from the code (key files, config files,
  environment variables, what reads each), verification with expected `jev doctor` output, update,
  uninstall and troubleshooting. A short section tells an AI agent to read the file raw, which questions to
  ask before installing, which commands to run, how to verify and what to report. Verification includes
  checks that need no key: a safety-floor denial through the hook, `hook_delivery` records in the ledger,
  and which doctor answers what (`jev doctor` for Jev, `datarim-doctor.sh` for task-file structure).
- README: an Install block near the top, with the quick path and a pointer for users who hand the
  repository to an AI agent. `AGENTS.md` points an installing agent to `INSTALL.md`.
- Project install: `--client claude|codex|cursor|all` (repeatable or a comma list) writes command files
  and, with `--with-jev`, hooks only for the chosen clients. The default is the recorded selection, else
  all three. An update with a shorter list removes the managed files and Jev hook entries of the clients
  left out; a hook file the install created goes too when nothing else is in it.
- Project install: `--claude-import` (opt-in) creates `CLAUDE.md` as a symlink to the project's
  `AGENTS.md`, because Claude Code reads `CLAUDE.md` and not `AGENTS.md`. It is created only when no
  `CLAUDE.md` exists. An existing file or link is never changed, and `--no-claude-import` or uninstall
  removes only a link the install made. A symlink is used rather than an `@AGENTS.md` import line, because
  the import was seen to be ignored in sessions started in a subdirectory.
- Project install: `--without-jev`, `--no-host-jev` and `--no-context` turn a recorded choice off.
- `jev doctor`: `hook_clients` lists the clients whose Jev hooks the install registered.

### Changed (behaviour change for scripted installs)

- **A fresh project install now requires an explicit Jev choice.** Without `--with-jev` or
  `--without-jev`, `install.sh` / `project_install.py` on a project with no installation exits with code
  `2` and prints, on stderr, the questions to ask the user: Jev (none, project or host), clients
  (`--client`), and the permission mode for the `jev*` launchers. Scripts that ran
  `install.sh --project P --init` must add `--without-jev` (the previous behaviour) or `--with-jev`.
  `--dry-run` still works without a choice and prints the same questions as a note. Updates of an
  existing installation keep the recorded choice and are unaffected. The reason: agents that installed
  from a summarized copy of the docs never asked the user anything.
- A `--with-jev` install prints the key file path on stderr and says to paste the key in an editor, not
  to `echo`/`printf` it (shell history).
- `jev doctor` reports `config_path`, the settings file Jev actually reads
  (`.datarim-runtime/jev-config.json`, or the host `config.json`). The plugin's `jev-control.json` carries
  a `_comment` marking it as the template; the installers drop that key from the copies they write.
- `INSTALL.md` and the README Install block open with a one-line instruction for AI agents.

### Fixed

- Updates remember `--with-jev`, `--host-jev`, `--context` and the client list, like `--expose-skills`
  already was. Before this, `update.sh --project <path>` without `--with-jev` quietly removed the project's
  Jev hooks and its `jev-config.json`, and an update without `--context` dropped the approved nested
  repositories. This replaces the "repeat the flags you installed with" advice in the Changed section
  below.
- `jev doctor` measures Codex hook trust for project installs. It used to read only
  `~/.codex/hooks.json` and match only host-install commands, so every project install got
  `not_measured` ("no Codex hook configuration"). It now reads `<project>/.codex/hooks.json` and checks it
  against the `trusted_hash` grants in `~/.codex/config.toml`, the same way as for host hooks. Run inside
  the project, `jev trust` grants trust to the project's own hooks. Only the host `jevcodex` launch still
  re-grants trust automatically.
- `jev doctor` reports a finding when a selected client's Jev hook file or one of its registered events is
  missing, and when managed command files are missing. After `.cursor/hooks.json` was deleted by hand it
  used to report `findings: []`.
- `jev doctor`: `native_agents_live` now reports, per client, whether the ledger holds `hook_delivery`
  records: `live`, with a count and the last delivery time. It was always `not_measured`.
- Hook commands and host launchers no longer contain a version-specific interpreter path such as
  `/opt/homebrew/opt/python@3.14/bin/python3.14`, which stopped every hook from running after a minor Python
  upgrade. They now use an unversioned name on `PATH` that points to the same interpreter, such as
  `/opt/homebrew/bin/python3`. The command string changes once, so Codex shows the hooks as changed;
  `jev trust` or the Codex prompt approves them again.
- The host `jev-hook` entry point is executable (mode `0755`) and its shebang names that same interpreter,
  so the documented check can run it directly.
- `jev stats` hints point to `jevclaude` / `jevcodex` / `jevcursor` instead of the retired `dr-claude-jev`
  and `dr-jev route`.

### Changed

- Install instructions are no longer restated across the README, tutorials and how-to guides; those pages
  link to `INSTALL.md`. Corrected in passing: an update must repeat `--with-jev`, `--host-jev` and
  `--context` (the getting-started page showed an update without them, which removes project Jev hooks);
  `jev doctor` exits `1` for any client that is not installed unless `--agent` is given; the Jev CLI
  reference now documents `jev permissions` and `jev trust` instead of stating that no permission or trust
  flags are ever added; host Jev's `--datarim-project` replaces the whole project list; a project install
  always writes command files and (with `--with-jev`) hooks for all three clients; one Jev key serves every
  client on a computer and an exported `TYPESAFE_API_KEY` is ignored; `codex_hook_trust` in `jev doctor`
  covers host Jev only.
- `JEV-V2-NOTES.md`, `JEV-INTEGRATION-REPORT.md` and the `working-with-jev-orchestrator` tutorial are
  marked as Datarim 2.x history (`dr-jev`, `dr-claude-jev`, user-scope install). The `dr-jev-control`
  plugin README no longer says Codex and Cursor run without hooks.
- `templates/security-workflow.yml` pinned a commit that no longer exists on the default branch after the
  history rewrite; it now pins the v3.1.2 commit and explains how to resolve a tag to its commit. The
  reusable workflow is named `reusable-security-audit.yml` in `AGENTS.md` and the `security-baseline`
  skill (they named a file that does not exist).

## [3.1.2] — 2026-09-24

### Fixed

- Templates copied into projects (`accepted-risk.yml`, `module.yaml`, `datarim-config.yaml`) named their
  validator as `${DATARIM_RUNTIME:-$HOME/.claude}/dev-tools/...`. Datarim 3.x installs nothing under the home
  directory, so with `DATARIM_RUNTIME` unset that command pointed at a missing file. They now use
  `${DATARIM_RUNTIME:?}`, which fails with a clear message instead.

## [3.1.1] — 2026-09-24

> Tagged but not published: the range held only documentation commits, which the release classifier does not
> publish. These changes ship in 3.1.2.

### Fixed

- Documentation now matches the 3.x code in several places where it still described 2.x behaviour:
  - `dr-orchestrate`: the resolver chain is `claude → codex → cursor` (`DR_ORCH_SUBAGENT_CHAIN`), not the
    retired Coworker backend. The chain, timeout, confidence threshold and escalation backend come from
    environment variables; the `subagent`/`escalation` keys shown for `user-config.yaml` were never read.
  - The runtime-support section of the use-cases tutorial no longer mentions Coworker, RTK or a
    `--with-cursor` flag; one project install serves all three clients.
  - Plugin links live under `.datarim-runtime/local/<category>/<plugin-id>/`.
  - Counts: `/dr-help` lists all 28 commands and 19 agents; the `cta-format` reference count,
    `security` (S1–S11), `utilities` fragment count and the `datarim-doctor` 8-pass migration are
    corrected.
  - Pre-3.0 leftovers: home-directory symlink-install text in `datarim-system`, `datarim-doctor`,
    `utilities/recovery` and several references; `progress.md` reads in `/dr-next` and related files;
    the `dr-output-stop` hook is registered in the project's `.claude/settings.local.json`. The
    `branch-integration-guard` and execution-host map paths are described as the code reads them, and
    the docs now say plainly that the project installer does not register the guard.
  - The publishing skill and `/dr-publish` no longer name a specific deployment's publishing tool,
    account handle or domains; they use generic placeholders.

## [3.1.0] — 2026-09-24

### Security

- `personal-id-forbidden.regex` no longer lists personal, consumer-project or host names: a public
  denylist of names publishes them. Names live only in the private overlay (local gitignored file, or the
  `PERSONAL_ID_OVERLAY` secret in CI); the shipped file keeps shape patterns only, and a test fails if a
  bare-word entry is added back.

### Added

- Bind pipeline verdicts to recorded acceptance criteria, test cases, immutable
  source scope and execution evidence. Failed attempts require correction and
  invalidate affected downstream evidence instead of retaining an earlier pass.
- Snapshot exact interaction-consumption receipts into heartbeats, with bounded
  validation and rejection of stale, foreign or malformed receipt state.
- Opt-in plugin `controller-continuation` (`plugins/controller-continuation/`)
  with the worker entry `/dr-continue-checkpoint`, for projects that run their
  own external controller. The entry reads a controller-bound ordinary answer,
  the complete controller provenance and the current workspace comparison from
  immutable runtime resources, then enters exactly the recorded stage with
  production HOLD retained. Control v3 adds a narrowly validated QA-to-DO
  restart after a reviewed source replacement. It is not a core command and is
  not counted among the 28. Roots are explicit arguments,
  `--runtime-root=` (default `/worker/runtime`) and `--workspace-root=`
  (default `/workspace`); no environment variable is read, and the runtime
  root must not be writable by the worker. The checkpoint carries a
  tracker-agnostic `trackerRef` (`null` or an opaque reference). Linux only:
  every other platform is refused before any I/O with
  `continuation_unsupported_platform` (CLI exit 3, empty stdout). There is no
  weaker portable mode.
- CI: new `node-tests` workflow runs every tracked `*.test.{mjs,js,cjs}` suite
  with Node 24 on `ubuntu-latest` and `macos-latest`. Discovery is fail-closed:
  zero files fails the job, and so does any skipped test on Linux.

### Fixed

- **Public surface depersonalised; the personal-identifier gate now sees the
  whole tree.** Consumer project names, consumer task IDs cited as provenance,
  maintainer host names, absolute home paths, a tailnet DNS suffix and
  owner-workspace paths are replaced with neutral descriptions or placeholders
  across skills, docs, tests and fixtures; a host-specific session handoff is
  removed. `personal-id-gate.sh` scans every tracked file instead of a
  hand-maintained directory list (root-level files were never scanned), the
  workflow runs on every change, and the denylist gains classes for consumer
  task IDs, vendor-specific tracker fields, home paths, agent project-state
  slugs and tailnet suffixes (the old host-family entry ended in a word
  boundary, so a plural host name slipped past it). Private names are merged from an optional
  `PERSONAL_ID_OVERLAY` secret. `redact_trace` no longer hard-codes one fleet's
  host prefix; set `DR_FLEET_REDACT_HOST_RE` for bare host names.
- **Jev floor silently off in Codex after another tool rewrote `hooks.json`.**
  Codex keys hook trust by position; an IDE relay inserting its hooks ahead of
  Jev's moved them off their approval, and Codex skipped them. New `jev trust`
  re-grants trust to Jev's own hooks (exact command match only, disabled hooks
  left alone, `config.toml.pre-jev-trust` kept); `jevcodex` does it at every
  host launch unless `JEV_NO_AUTO_TRUST=1`.
- The receipt heartbeat helper ships in the project runtime and runs from it;
  informational quick lookups stay explicitly uncertified without creating task
  or evidence artifacts.
- Require source-reading roles, including isolated reviewers, to verify approved
  sanitized-source bindings before reading classified sensitive inputs. Preserve
  compact bindings in the non-truncatable session layer.
- Fail session saves when protected content or serialized metadata cannot fit;
  preserve existing session bytes on failed appends. Include receipt regressions
  in normal CI discovery and capacity regressions in the macOS portability job.
- The evidence gate rejects acceptance contracts and evidence bundles whose JSON
  repeats an object key, instead of letting the last duplicate silently replace
  an earlier case or failed status.
- `deploy-deferred` PRD items schedule a live check instead of waiving it; no
  stage may presume an operator override. Delegated stages carry selected
  bindings and inherited measurements as historical evidence, and the
  acceptance loop loads the customer-delivery rules before baseline creation.
- Frontend evidence for animated panels must be captured in a settled viewport.
- Testing guidance: negative controls for critical evidence assertions, custody
  safety paired with owner progress, and delivery-path fidelity for packaging,
  installation, upgrade and rollback smoke evidence.

## [3.0.0] — 2026-09-23

Datarim becomes project-local, and Jev ships as its own tool that works with or
without Datarim.

### Breaking — migration note

The global installation model is gone. Nothing is installed into `~/.claude`,
`~/.codex` or `~/.cursor` any more, and the old flags no longer exist:

| Before (2.x) | Now (3.0) |
|---|---|
| `./install.sh --with-claude` / `--with-codex` / `--with-cursor` | `./install.sh --project <path> --init` |
| symlink or copy mode, `~/.claude/local/` overlay | everything lands in `<project>/.datarim-runtime/` |
| `./update.sh` (no arguments) | `./install.sh --project <path>` (or `./update.sh --project <path>`) |
| framework rules copied into your `AGENTS.md` / `CLAUDE.md` | read from `.datarim-runtime/` by each command |

To migrate a machine that ran 2.x:

1. Remove the old global wiring — the symlinks in `~/.claude/{agents,skills,commands,templates,scripts,dev-tools}`
   (and the Codex/Cursor equivalents) that point into your Datarim checkout.
   Remove only links that resolve into the checkout; leave anything else.
2. Run `./install.sh --project <path> --init` (add `--with-jev` for Jev).
3. `source <path>/.datarim-runtime/activate.sh && jev doctor`, then `/dr-help`.

### Added

- **Jev without Datarim.** `scripts/jev_host_install.py --client claude|codex|cursor`
  installs a revision-pinned host runtime with the launchers `jev`, `jevclaude`,
  `jevcodex`, `jevcursor`. Per-prompt routing advice (model tier, fan-out,
  context budget, validation policy), a deterministic safety floor that needs no
  key and keeps working under `jev off`, `jev doctor [--api]`, `jev stats`,
  `jev on` / `jev off`. The key lives in `~/.config/jev/credentials/api-key`
  (host) or `config/credentials/jev/api-key` (project), created empty with mode
  0600 and never overwritten. See `documentation/how-to/jev-without-datarim.md`.
- **Datarim with Jev.** `--with-jev` for a project runtime, `--host-jev` to reuse
  an installed host Jev without duplicate hooks. With a project catalogue, Jev
  also names the skills, agents, commands and templates that apply to a prompt.
- **Datarim runs only when a `/dr-*` command is invoked.** The install adds
  nothing to `AGENTS.md`, `CLAUDE.md` or `.gitignore`; each command names the
  project's runtime and tells the agent to read the framework rules from it.
  Everything the install generates is hidden through the clone-local
  `.git/info/exclude`, so `git status` stays clean — safe in a repository shared
  with people who do not use Datarim. Measured on Claude Code 2.1.280, an empty
  session's starting context grows by 1,579 tokens (the command list), against
  5,329 under the previous install, which exposed every framework skill and
  wrote the rules into `AGENTS.md`. `--expose-skills` exposes the skills again;
  it is off by default.
- **Launchers pass client options through.** `jevclaude --dangerously-skip-permissions`
  now works without `--`; client options that take a value keep it, per client.
- **`jev permissions full|ask`** stores whether `jevclaude` / `jevcodex` /
  `jevcursor` start without permission prompts (Claude
  `--dangerously-skip-permissions`, Codex `--dangerously-bypass-approvals-and-sandbox`,
  Cursor `--force --approve-mcps`). Off by default; `JEV_PERMISSIONS` overrides it;
  a permission option you pass yourself wins; `jev doctor` and `--dry-run` report
  it. The Jev safety floor still denies force pushes and protected deletes in this
  mode — measured live on Claude, Codex and Cursor.
- The Datarim MCP server can be registered against a project runtime
  (`.datarim-runtime/cli/mcp/datarim-mcp-server.sh`); the installer no longer
  registers it.
- Integrate directory-scoped Code Contracts as persistent implementation invariants: dependency-free `CONTRACTS` validation, `/dr-do` and `/dr-verify` workflow guidance, Layer-1 verification, upstream-compatible skill, and reference documentation.

### Fixed

- **Codex trust survives Jev upgrades.** Codex hashes each hook's command into
  `trusted_hash` and silently skips a hook whose hash moved. The host installer
  now registers a stable command (`~/.local/share/jev/bin/jev-hook`) that resolves
  the active release, so an approval given once is kept. `jev doctor` recomputes
  the hash Codex compares and reports each Jev hook as `trusted`, `modified`,
  `untrusted` or `disabled`. Hosts installed before this change ask for
  **Trust all and continue** one last time after upgrading.
- The project installer ships only what the repository tracks; git-ignored files
  in the source checkout (for example a client's own skills left in `skills/`)
  are no longer copied into projects.
- `/dr-init` no longer appends to `.gitignore`.
- `dev-tools/check-version-consistency.sh` reads the workspace and site files
  from the framework's real location; since the checkout moved, all twelve
  cross-root checks had been skipped without a word. Absent surfaces are now
  counted in its verdict.
- `/dr-plugin` documentation named `~/.claude/local` as the install target;
  plugins go to the project's `.datarim-runtime/local`, as the script enforces.
- Updating or uninstalling no longer leaves the directories of retired files
  behind (105 empty `.claude/skills/<name>/` directories on one real project).
- The install guides (`getting-started`, `multi-runtime`, README) described the
  retired global install; rewritten.
- `jev doctor` measures `datarim_enabled` from the installation manifest instead
  of an environment variable nothing set.
- `shellcheck-extracted` no longer fails on `session-handoff-writer`'s documented
  invocation.
- Accept `--max-seconds` on `dr-jev-live`'s own CLI as a float, matching how `jev.py` declares and forwards it; the two disagreeing (`float` vs `int`) made every `--live --max-seconds N` call fail with `invalid int value` regardless of N.
- Fail closed when the spec-graph adapter returns malformed or schema-incompatible JSON instead of treating parse failure as a clean result; verification summaries now distinguish executed from skipped checks.
- Scope PRD waivers in shared `tasks.md` to the current task section so a sibling task's waiver cannot authorize the active task.
- Route remaining verification/spec/provenance/token-cost/stage-probe task-ID checks through canonical schema regexes, including digit-bearing prefixes such as `C2M`.
- Distinguish unsupported `absent` evidence from deterministic `verified_absence`, and remove review quotas that incentivized fabricated findings.

## [2.67.5] — 2026-09-04

### Fixed

- Accept registered task prefixes that contain digits after the required leading upper-case letter (for example `C2M`) across commands, validators, orchestration, snapshots, heartbeat parsing, and ID allocation; retain strict length, case, and four-digit sequence validation with regression coverage.

## [2.67.4] — 2026-09-04

### Fixed

- Preserve validated `severity-overrides` values in the preflight composite action instead of replacing them with input defaults in the downstream run step; add executable regression coverage for both default and override paths.

## [2.67.3] — 2026-09-04

### Fixed

- **Known-fix query diagnostics.** Local recall now reports candidate, parsed,
  and unparseable counts plus the first bounded contract error. A corpus with
  candidates but zero valid records exits 2 after emitting diagnostic JSON,
  so a broken producer can no longer masquerade as a genuine empty result;
  mixed corpora remain usable with an explicit `partial` status.

### Security

- **Public fixture hygiene.** The retired infrastructure-address fixtures now
  use RFC 5737 documentation space, removing four obsolete personal-ID gate
  suppressions and keeping those files inside the normal shipped-surface scan.
- **Fleet-detail minimization.** The reusable security workflow preserves its
  portability evidence with anonymous runner roles instead of publishing the
  fleet's real hostnames.
- **Protected-main completeness.** Version consistency, task-ID and regression
  checks, and all eight Bats shards are required on `main` in addition to the
  existing SAST and secret-scanning contexts.

## [2.67.2] — 2026-09-03

### Changed

- **Catalogue and macOS test parity.** Reference documentation now accounts for
  all 78 shipped skills, including the five Fleet tier skills, and the
  spec-graph regression fixtures use portable insertion logic so the same
  negative controls run on BSD/macOS and GNU/Linux.

### Security

- **Protected-main release authority.** Releases are dispatched from the
  workflow on protected `main`, require an SSH-signed annotated tag that peels
  to that exact commit, and publish checksum, Cosign bundle, SBOM, and GitHub
  provenance evidence.
- **Exact-head SAST.** Repository-owned Semgrep rules and Python CodeQL now run
  on the exact pull-request or `main` commit and upload stable SARIF categories.
- **Reduced privileged automation.** Obsolete consumer-specific replay and mutable SHA-bridge
  workflows were retired; Dependabot write authority is bound to the complete
  trusted event tuple; Python workflow tools are exactly version pinned.

## [2.67.1] — 2026-09-02

### Fixed

- **Bound macOS customer-delivery shards.** The trusted-review registry cases
  that exceeded the macOS shard ceiling are now split across two exact shards
  (functional 27/37 covers ordinals 131–135 and functional 28/37 covers
  ordinals 136–140). The shard-runner regression matrix and its macOS test
  interpreter fixture use the platform's resolved `true` binary, preserving
  the same checks on BSD/macOS and GNU/Linux.

## [2.67.0] — 2026-08-16

### Added

- **`EH_STATE` — telling apart the two meanings of exit 0 in the execution-host
  resolver.** `eh_decision` returns `0` for BOTH «this host is the declared
  execution host» and «this workspace has no mandate at all», so a guard that
  was never installed is indistinguishable, by exit code alone, from a guard
  that ran and passed. Both are silence, and a machine with no protection
  whatsoever therefore reads as healthy — which is how a real outage stayed
  invisible while a second machine, mis-wired the other way, denied every task
  on its own declared `required_host`.

  The exit code is deliberately left overloaded: every consumer branches on
  `0 == proceed`, so minting a distinct code for *unconfigured* would silently
  route it into their `*)` deny arm and start denying on every unconfigured
  workspace worldwide. Instead, `eh_decision` and `eh_decision_intent` now set
  **`EH_STATE`** in the caller's shell (they are functions, not subshells):
  `on-host` | `unconfigured` | `off-host` | `fail-closed` | `readonly-bypass`.
  Read it when you need the reason; ignore it and behaviour is byte-for-byte
  what it always was. Deliberately not exported — an exported copy would go
  stale in subshells while still looking authoritative. Read-only intent is
  labelled `readonly-bypass`, not `on-host`, because it short-circuits before
  any host resolution and reporting it as a pass would be the same false-health
  claim in a new place.

- **`dev-tools/check-execution-host-health.sh`** — answers "is this machine
  actually gated?" without inferring health from silence. Runs the resolver
  twice: a POSITIVE control as the real current host, and a NEGATIVE control
  under a hostname that cannot match, which must be denied. A control that has
  never been observed denying has not been observed at all. Reports
  `UNCONFIGURED` out loud instead of passing quietly, and fails closed (exit 2)
  on a missing library or unresolvable root. Regression:
  `dev-tools/tests/check-execution-host-health.bats` (10 tests, including two
  mutation controls that seed a non-denying resolver and assert the check goes
  red — a health check that cannot fail is the defect it exists to detect).

### Changed

- `CLAUDE.md` § S10-bis now documents `EH_STATE` and requires health checks to
  assert `EH_STATE=on-host` rather than `rc=0`, and to prove a deny under a
  foreign hostname.

## [2.66.2] — 2026-08-13

### Fixed

- **Hard-gated action enforcement.** The core autonomy resolver now validates
  and enforces the configured `hard_gated_actions` list before space-level
  release carve-outs or other automatic policy decisions. Missing or malformed
  hard-gate configuration fails closed as an invalid policy.
- Added regression coverage for hard-gate precedence and the missing-list
  invariant.

## [2.66.1] — 2026-08-13

### Changed

- **TUNE-0592 framework-batch reconciliation.** The current-main-adjudicated
  A/C/D residue from PR #371 is now the canonical tree, including its
  delegation-flow, external-target, gate-token-registry, behaviour-drift, and
  network-exposure coverage; superseded rescue branches were retired.

### Fixed

- **Shared-mode pre-archive schema reachability.** The existing schema gate now
  runs after per-file hunk attribution and before every shared-mode return, so
  own, mixed, or unattributed dirty state cannot mask malformed ledgers. The
  explicit `--no-schema-check` escape remains unchanged. (#372)

## [2.66.0] — 2026-08-12

### Added

- **Module manifest gate.** `dev-tools/check-module-manifest.sh` validates a
  `module.yaml` bundle descriptor (schema version, semver, kebab-case id,
  non-empty skill list, per-skill summary, `requires`), with
  `templates/module.yaml` as the shipped example and
  `documentation/reference/module-manifest.md` as the reference. Recovered from
  the accumulated framework batch by INFRA-0394.
- **MCP server for the Datarim catalog.** `cli/mcp/datarim-mcp-server.sh` plus
  `cli/mcp/lib/{mcp-catalog,mcp-frontmatter}.sh` expose commands, skills and
  agents over MCP (list / resolve / body, path-confined, size-capped);
  `cli/mcp/register-codex-mcp.py` writes `[mcp_servers.datarim]` into
  `~/.codex/config.toml` by direct file surgery, wired into `install.sh`
  (`--no-codex-mcp` opts out). Reference: `documentation/reference/mcp-server.md`.
- **Three review skills split out of the monolithic adversarial pass** —
  `adversarial-review` (break the artifact), `edge-case-hunter` (boundary and
  degenerate inputs), `structure-review` (does the document hold together).
  Loaded at the `/dr-plan` Transition Checkpoint and `/dr-qa`.
- **QA-block validator** `dev-tools/lib/validate-qa-blocks.awk`, plus the
  `dr-auto` dogfood retrospective how-to and two evolution design notes
  (partial-milestone-closure AAL draft, project-init secrecy scaffold).
- **Preflight caller contract enforced.** The composite preflight action now
  validates its caller's inputs against `consumers.yml` instead of trusting
  them, exposes the Ops Bot notification outcome as an explicit output
  (`not-needed` / `sent` / `skipped-no-key`), and reports timesync state with a
  measurable offset and preserved threshold precision rather than a bare
  ok/fail.

### Changed

- **Telegram article publication contract.** A Telegram article is exactly two
  sequential ordinary channel posts in one `chat_id` — media plus bold title,
  then title plus full text plus the single linked CTA — with no
  `reply_to_message_id`, `message_thread_id`, discussion-group or comment
  routing, and a read-back gate over both returned ids. The channel-comment
  recipe stays documented for non-article posts.
- **Publishing rules hardened against rollout regressions** — pseudographic
  diagrams, template signposting, oversized social video, and premature
  narration/media rollout are now called out explicitly; the language
  exceptions the rules rely on pass the shipped-surface gate.

### Fixed

- **Reserved-prefix shadowing is reported instead of applied silently.** Universal
  area prefixes (`DEV`, `QA`, `WEB`, `INFRA`, …) resolve before a consumer's
  `## Task Prefix Registry`, so a project row repeating one of them was discarded
  with no output. A project declaring `| DEV | My app | general |` therefore
  believed its archives routed to `general/` while `--probe-prefix=DEV` kept
  answering `development` — and because project instructions typically tell agents
  to resolve the subdir via the probe «rather than assuming», an obedient agent
  creates a stray `archive/development/` tree and strands the archive outside the
  corpus later prior-art greps search. `prefix_to_area()` now emits a `WARN`
  naming both the reserved value and the ignored project value; agreement between
  the two tables stays quiet. **Resolution precedence is unchanged** — the
  anti-shadowing guarantee (`T-PFX-10`) is deliberate and intact. Documented in
  `skills/datarim-system/task-identity-and-context.md` § Project Prefix
  Resolution, `skills/datarim-doctor/SKILL.md`, and the `CLAUDE.md` registry
  section, all of which previously said «do not repeat them here» without stating
  what happens if you do.
- **Pre-archive schema gate is reachable, and the indent bypass is closed.** Two
  independent bypasses let non-compliant ledger rows accumulate unseen (one
  workspace carried 24 with the gate reporting nothing). `check_schema_compliance`
  ran only when every passed repo was clean, so any dirty repo — the normal state
  of a multi-repo workspace — skipped it; the check is hoisted ahead of the
  dirty-repo branch and runs unconditionally. The violation scan anchored at `^-`,
  exempting indented bullets; it now matches `^[[:space:]]*-` and strips the
  indent before applying the canonical regex. The doctor's `EMITTED_COUNT`
  data-loss counter carried the same flush-left-only anchor and is widened too.
  Both fixes are mutation-tested.
- **Gitleaks allowlist for the fleet-evolution audit fixture.** CI scans
  `--log-opts="--all"`, so the placeholder `Authorization: Bearer` header in
  `tests/fixtures/fleet-evolution/audit/cli-audit-fixture.jsonl` (RFC 2606
  documentation domain, carried only by archived refs) tripped the
  `curl-auth-header` rule on every PR. The path-scoped allowlist entry suppresses
  the one fixture; a real token planted outside the allowlisted path is still
  detected (verified in both directions).

## [2.65.0] — 2026-08-09

### Added

- **Prefix-agnostic task-ID provenance gate.** The history-agnostic scanner now
  covers public runtime instructions, four public documentation categories,
  root entry documents, and five shipped text extensions. A fail-closed
  POSIX-awk parser rejects malformed or nested hatches and provenance labels
  inside otherwise valid illustrative blocks. Exact path exemptions, portable
  lexical boundaries, NUL-safe traversal, and directory diff error handling
  close the previous silent bypasses. CI and Bats pin the widened contract.
- **Public-site parity.** The site contract now rejects every generic
  two-to-ten-letter task prefix instead of maintaining a closed prefix list;
  novel-prefix and adjacent non-ID controls run on every site test.

- **TUNE-0564 VERSION↔tag parity gate.** `dev-tools/check-version-tag-parity.sh`
  fails when the version declared in `VERSION` has no matching `v<VERSION>` tag
  on origin — the silent half-release (bumped manifest, never-pushed tag, no
  release workflow, no artefacts) that both v2.62.0 and, initially, v2.64.0
  fell into. Wired as a blocking `framework-gates` job on the main-push event
  only (a release PR legitimately bumps VERSION before the tag exists), with a
  15-minute wait window for the normal merge→tag gap. Mutation-tested
  regression: `tests/check-version-tag-parity.bats`.
- **TUNE-0565 runtime drift check.** `dev-tools/check-runtime-drift.sh` fails
  when the agent runtime (`$CLAUDE_DIR/{skills,commands,agents}`) symlinks into
  a git checkout sitting on a feature branch (or detached off any release tag),
  or when scopes resolve into different checkouts — the state where every agent
  on a host silently serves stale rules. Skips copy-mode installs; accepts a
  release-tag pin. Wired as a blocking step in `validate.sh`. Mutation-tested
  regression: `tests/check-runtime-drift.bats`.

### Changed

- Removed historical task provenance and dead task-description links from the
  governed public corpus while preserving load-bearing rules and narrow
  illustrative examples. The fleet hook check now probes the semantic invariant
  `missing read targets fail closed` rather than a historical identifier.

### Fixed


- **TUNE-0566 closure-gate `\E` false block.** `dev-tools/closure-gate.sh` verified
  landed lines with `git grep -F`, which implements fixed-string matching by
  wrapping the pattern in `\Q...\E` — so any pattern containing a literal `\E`
  ended the quoting early and the remainder was parsed as a regex. Every
  `\Exception` / `\ErrorException` reference in a PHP repo was therefore
  invisible to gate 0.13, producing a false "work is not on main" archive block
  (observed at a consumer project's `/dr-archive`: 4 of 4 flagged lines contained
  `\Exception`, all of them demonstrably on `main`). The check now reads each
  blob and pipes it to GNU `grep -F`, which has no such escape layer. Verification
  is two-pass to keep it fast: per-path first, then ONE batched `grep -F -f` scan
  of the base tree for the leftovers — a per-line repo-wide scan is
  O(lines x files) subprocesses and pushed a 60-line / 1161-file case past two
  minutes (now ~15s). Substring semantics and the rename fallback are unchanged.

- **TUNE-0568 `/dr-quick` emitted a malformed `tasks.md` row.** Step 3 named the
  field values as prose ("`status in_progress`, `priority P3`, `complexity L1` by
  convention") without showing the emitted line, so agents interpolated the field
  NAMES into the row — `· status done · priority P3 · complexity L1 ·` — which
  does not match `ONELINER_RE`. Every fast-lane row written this way was
  non-compliant (33 such rows found in one consumer workspace, all of them
  completed tasks that had also never been removed). Step 3 now shows the exact
  line shape and states that a completed task's row is REMOVED at archive time,
  `ONELINER_RE` having no `done` status because completion history lives in
  `documentation/archive/`.

- **TUNE-0567 deferral-prose line-scoped false positive.**
  `dev-tools/check-deferral-prose.sh` judged self-infliction per PARAGRAPH, which
  over-matches on a long single-line bullet: a deferral phrase about file A and an
  unrelated mention of touched file B share a "paragraph" only because they share
  a line. Co-occurrence is now narrowed to the SENTENCE when — and only when —
  both tokens appear on the same line; a basename in the same sentence, on another
  line of the paragraph, or in a line with no sentence punctuation still blocks
  exactly as before (fail-open to the paragraph verdict). Sentence boundaries are
  `. `, `; `, `! `, `? `, so filenames and version numbers stay intact.
- **v2.64.0 release completed.** The v2.64.0 cut merged without its annotated
  tag, so no release pipeline ran; the tag was created on the release commit
  and the signed release (tarball + SBOM + cosign bundles + provenance) is now
  published. Audit record: `documentation/release-audit/release-2.64.0.md`.

## [2.64.0] — 2026-08-05

### Added

- **TUNE-0112 `rotation-runbook` skill.** New reference skill
  `skills/rotation-runbook/SKILL.md` — credential-rotation playbook distilled
  from three real rotation exercises: consumer inventory + secret-store↔producer
  truth-check, deliberate grace-window choice, auth-scoped revoke/issue
  verification (false-green trap), full producer-payload replay over minimal
  probe, canonical secret-store path discipline, rotation-log entry, and
  leak-response addenda (rotate-before-scrub, local-mirror backup, fresh-clone
  scrub verification). Deferred activation trigger (≥3 similar tasks) fired.
  Skill count 68 → 69 across CLAUDE.md / README / skills reference.

### Changed

- **TUNE-0308 outsider-friendly English pass on the shipped surface.** The
  residual paraphrasable Russian prose hiding behind `allow-non-ascii` markers
  is now English: agent-facing placeholder instructions inside the per-wish QA
  fixture and the operator-goal paraphrases in `commands/dr-qa.md`,
  `commands/dr-init.md`, `commands/dr-archive.md`, `skills/compliance/SKILL.md`,
  `skills/stage-snapshot-writer/SKILL.md`, and the init-task boilerplate
  blockquotes in `skills/init-task-persistence/SKILL.md` (the schema-locked
  placeholder `_(пусто на момент создания)_` and all canonical operator-output
  tokens stay, per the English-only policy carve-outs). Jargon defined on first
  use: FB-rules and V-AC glossed with definition links in `commands/dr-qa.md` /
  `commands/dr-plan.md`, Class A/B glossed in `commands/dr-archive.md`; three
  circular self-`[definition]` links removed from
  `skills/autonomous-mode/SKILL.md`. <!-- allow-non-ascii: literal-schema-locked-placeholder-token-cited-verbatim -->

### Fixed

- **CI: `dtolnay/rust-toolchain` pin repinned** in
  `.github/workflows/reusable-security-audit.yml` — the previous SHA was
  orphaned by an upstream branch rebase and tripped zizmor's impostor-commit
  (HIGH) audit on every PR.

## [2.63.0] — 2026-08-04

### Added

- **TUNE-0102 TDD enforcement toggle.** New core-owned, metadata-only,
  default-on plugin `plugins/tdd-enforcement/` with a stateless workspace
  resolver `scripts/tdd-enforcement-state.sh` (prints `required` |
  `optional`, fail-safe `required`). `/dr-plugin disable|enable
  tdd-enforcement` records/removes an exact tombstone under a backward-safe
  `## Disabled Defaults` manifest section without touching runtime symlinks;
  `list` reports `enabled (default)` / `disabled (default)`; `doctor` gains
  check 10 (`disabled-defaults`). Optional mode relaxes strict RED-first
  ordering only — meaningful automated tests and all downstream quality
  gates remain mandatory. Wired into `commands/dr-do.md`,
  `agents/developer.md`, `skills/testing/tdd-discipline.md` § Enforcement
  Toggle. Suites: `tests/tdd-enforcement-toggle.bats` (30),
  `tests/tdd-enforcement-instructions.bats` (10).
- **Narrative-parity dimension for the repo↔site drift detector.** Opt-in
  `--narrative` flag on `dev-tools/check-repo-site-sync.sh` audits per-artefact
  narrative freshness across the registry `page_bindings`: orphan site pages
  whose repo artefact was removed, stale slash-command tokens with no matching
  command artefact (a retired command still narrated in the repo corpus is
  accepted as a shared historical reference), and stale `--flag` tokens found
  in no repo artefact. Deterministic pure-shell heuristics with a path-context
  boundary guard; MEDIUM severity; mutation-verified Bats coverage.

- **Agent frontmatter gate** — `dev-tools/check-agent-frontmatter.sh`
  enforces the runtime-agnostic agent contract: `model: inherit` (hardcoded
  model-generation names FAIL) plus a `metadata.model_tier` drawn from the
  canonical `tiers:` set in `config/model-tiers.yaml` (parsed at run time,
  fail-closed on a missing registry). Wired blocking into
  `.github/workflows/framework-gates.yml` job `frontmatter-schema` alongside
  the previously-unwired `check-skill-frontmatter.sh`. Regression:
  `tests/check-agent-frontmatter.bats`.
- **`wiki/_raw_/` semantic orphan-content check** —
  `dev-tools/check-wiki-raw-orphans.sh` (standalone per the Validation
  Discipline, not a datarim-doctor branch): flags raw-dump files whose
  basename shares zero tokens with their first content heading/line
  (deterministic basename-vs-heading token-overlap heuristic, pure
  bash+grep; substring overlap counts; token-less files are skipped, never
  flagged). `--check` exit 0/1, `--report` detail, no-op exit 0 when the
  target dir is absent. Regression: `tests/check-wiki-raw-orphans.bats`.
- **Release environment policy as code** — `.github/environments-policy.yml`
  declares the `release-auto` / `release-manual` deployment-branch-policy
  (both must allow the `v*` TAG pattern) with a repo-recreate recipe in its
  header; `dev-tools/check-release-env-policy.sh` validates the declaration
  (`--check`) and compares the live policy via `gh api` (`--live`, advisory
  fail-soft without a token, `--strict` to hard-fail on drift). Wired as an
  advisory step in the release workflow's classify job, before the
  environment gate can reject a tag opaquely. Regression:
  `tests/check-release-env-policy.bats`.

- **TUNE-0232 — anti-decay regression for the pre-push local-validator
  checklist.** `tests/tune-0232-prepush-validator-wiring.bats` extracts the
  "Pre-push local validation (advisory)" section of
  `skills/security-baseline/SKILL.md` and asserts all three validator
  invocations (`check-security-policy.sh --validate-yaml`,
  `check-expectations-checklist.sh --verify`, `actionlint`) appear inside the
  section itself, not merely elsewhere in the file.
- **TUNE-0204 — prose-contract regression for the `/dr-plan` stdlib-symbol
  advisory.** `tests/tune-0204-dr-plan-stdlib-advisory.bats` pins the
  standard-library symbol/module coverage bullet in `commands/dr-plan.md`:
  the missing-import surface case (a wrong/renamed stdlib symbol still gets a
  plan-time flag) and the already-imported pass-silently semantics (a
  project-grep miss alone must not fail the plan).

### Removed

- **fb-rules deprecation copy retired** — the one-cycle deprecation copy
  `plugins/dr-orchestrate/rules/fb-rules.yaml` is deleted; canon stays
  `dev-tools/rules/fb-rules.yaml`. The plugin shims (`rules_loader.sh`,
  `action_gate.sh`) drop their inline/plugin-local fallback and resolve
  core-only (runtime install first, repo-relative core second; explicit
  `DR_ORCH_FB_RULES` / `DR_AUTONOMY_RULES` overrides unchanged). A missing
  core loader now fails closed (exit 2) instead of silently degrading.
  Regression: `tests/test-fb-rules-core-resolution.bats` (renamed from the
  shim suite).

### Changed

- **TUNE-0563 PRD-amendment sidecars decision recorded.** The recovered
  machine-validated immutable-sidecar implementation is deliberately NOT
  landed; the prose amendment contract in `skills/immutability/SKILL.md`
  stands. ADR: `datarim/creative/creative-prd-amendment-sidecars-decision.md`;
  permanent rejection record in `documentation/how-to/evolution-log.md`.

### Fixed

- **Skill-count drift in shipped docs.** README's skill-catalogue pointer and
  the CLAUDE.md supporting-fragment-directory count now match the artefacts on
  disk.

- **TUNE-0553 — `next-free-id.sh` fails CLOSED on a ledger-less root.** The
  allocator silently returned `<PREFIX>-0001` (exit 0) when pointed at a root
  carrying neither `datarim/tasks.md` nor `datarim/backlog.md` — including the
  tempting misuse of passing the `datarim/` directory itself as
  `DATARIM_ROOT`. Both shapes now exit non-zero with a message naming the
  expected layout (workspace root = parent of `datarim/`) and a parent-hint
  for the subdir misuse. Regression: Group E in
  `tests/tune-0542-next-free-id-claim-surfaces.bats`.
- **TUNE-0549 — framework hygiene: tracked `documentation/` was gitignored;
  reassert-wiring lint was advisory.** (1) The blanket `documentation/` ignore
  rule contradicted the deliberately tracked docs tree (~44 files) and forced
  `git add -f` on every new doc; the tree is canon, the rule is removed
  (regression: `tests/tune-0549-framework-hygiene.bats`, using
  `check-ignore --no-index` because index-aware `check-ignore` never reports
  tracked files). (2) `check-dr-auto-reassert-wiring.sh` moved out of the
  `linter-run` job into its own blocking `dr-auto-reassert-wiring` job in
  `dev-tools-lint.yml`, matching its fail-hard header; workflow-wiring
  assertions added to `tests/check-dr-auto-reassert-wiring.bats`.

## [2.62.0] — 2026-08-03

### Changed

- **TUNE-0196 backlog schema fork is superseded.** The later field-proven
  backlog contract already permits a single-line inline pending-work
  description without a task-description pointer, while `tasks.md` and
  `activeContext.md` retain required pointers. The system skill, Doctor skill,
  and backlog template now match the canonical regex split in
  `scripts/lib/schema-regex.sh`; a focused regression pins both sides without
  changing Doctor runtime behavior.

## [2.61.0] — 2026-08-02

### Added

- **Archive-landing truth gate (`dev-tools/check-archive-landing.sh`).**
  Direction A checks archive artefact paths and cited commits against the
  content actually present on the verification ref, distinguishing removed,
  moved, foreign, unverifiable, and squash-landed evidence. Direction B is an
  advisory stale-label scan for open backlog rows. The gate is scope-guarded
  against cross-repository false verdicts, reports undated archives instead of
  guessing dates, and ships 16 focused Bats contracts including mutation
  coverage. It is wired into the framework gates and the template-path gate
  is now enforced by CI.

### Fixed

- **Relanded the snapshot TASK-ID regex fix.** Slug-suffix follow-up IDs now
  remain resumable after the archived change was recovered and landed under a
  squash merge.

## [2.60.1] — 2026-08-02

### Fixed

- **`head -c 0` is GNU-only and silently disarmed the snapshot size cap on macOS.** An oversized `--options-file` makes the frontmatter alone consume the whole 8192-byte cap, so `max_body` is deliberately clamped to `0` and the truncation path runs with a zero byte count. GNU coreutils accepts `head -c 0` and emits nothing; BSD/macOS `head` rejects it with `illegal byte count -- 0` and exits 1. Under `set -e` that aborted the writer **before the cap check could fail closed** — converting a hard guard into a silent pass. Linux-only CI kept the suite green while `tests/stage-snapshot-e2e.bats` "oversized options fail closed" was already failing on clean `main` on macOS. The zero case is now an explicit truncate; the regression test is mutation-verified.

### Added

- Wrapper-level snapshot regressions covering the frontmatter/body separator (an ordinary body without a leading newline must not glue to the terminator) and the 999-to-1000 decimal-width boundary for the declared byte size.

## [2.60.0] — 2026-07-31

> Final release before the framework enters maintenance/reuse.

### Added

- **Release-ledger drift gate (`dev-tools/release-ledger-report.sh`).** Fails when a version is bumped in the framework version header but never cut as a CHANGELOG section — the exact defect above, which had gone unnoticed for six releases because nothing checked for it. Boundaries are *derived* from the version-header history rather than hardcoded, so the gate keeps working as versions advance; `--report` prints the per-version commit/PR mapping, `--bullets` maps each `[Unreleased]` entry to its true section, and `--check` asserts both zero orphans and zero undocumented versions. Proven falsifiable rather than merely asserted: run against the pre-fix ledger it exits 1 and names all six drifted versions; against the fixed ledger it exits 0. (TUNE-0558)

- **The closure gate now checks the ledger, not just the code.** `dev-tools/closure-gate.sh` asserted that a task's *content* reached `origin/main`, but not that the task was ever *accounted for*. A 2026-07-31 sweep found merged tasks with no ledger row at all — invisible to every status query, and passing the content check cleanly. The gate now also requires a row **starting with** the task id. Anchoring matters in both directions: an unanchored match would report a row as present when some other row merely cites the id (`supersedes TUNE-0541`), which is the same false-clean the gate exists to prevent. `--ledger` names an index explicitly and makes the check mandatory; `--require-ledger` fails closed when no index exists; with neither, a root that has no Datarim ledger is skipped with a note, so existing callers are unaffected. +8 bats cases covering the missing-row, citation-inside-another-row, prefix-collision (`TUNE-0541` vs `TUNE-05410`), table-shape, missing-file and backward-compatible paths. (TUNE-0558)

- **Cross-KB evolution digest (`cross-kb-evolution-digest.sh`), read at `/dr-archive` Step 0.5.** Datarim self-evolution runs per-KB: each managed knowledge base keeps its own `datarim/history/evolution-log.md`. When a task in a *non-framework* KB evolves the shared runtime, the entry lands in that KB's log and never reaches the operator watching the framework KB — and project-local feedback-memory lessons decay entirely. New strictly read-only tool merges the per-KB logs into one source-tagged digest with two buckets: **framework EVOLUTION** (shared-runtime changes already made elsewhere — not to be re-proposed) and **PROMOTION candidates** (project-local lessons that may warrant framework evolution). Roots come from repeated `--kb`, a `--config` file (read, never sourced), or `--discover <parent>`; `--since`, `--json`, and `--out` (atomic write, refuses a symlink target) are supported. Rows are treated as untrusted data throughout — never `eval`'d, never sourced, and the Target column is classified by string prefix only, never opened as a path. **No KB is ever silently absent:** each root renders an explicit `OK` / `MISSING-ROOT` / `NO-LOG` / `EMPTY` / `PARSE-ERR` / `SYNC-STALE` status, so a typo'd or unsynced root cannot be misread as "that KB had no evolution". Wired as a MANDATORY read in `/dr-archive` Step 0.5 before evolution proposals are drafted, and its suite added to the `dev-tools-lint` bats job (`dev-tools/tests/*.bats` is not swept by `bats tests/`). 26 bats, including two anti-decay wiring assertions. (TUNE-0543, relanding orphaned work per the closure programme)

- **Gated local archive auto-commit.** `/dr-archive --auto-commit` can now
  capture a globally clean repository boundary and commit only the task's
  archive document plus optional final snapshot through hook-free Git
  plumbing. The default-off path, foreign-change refusals, and explicit skip
  preserve shared-workspace safety; no remote, tag, release, or version action
  is performed. (TUNE-0365)

- **Framework version accountability.** `/dr-init` now pins an immutable
  repository baseline, while `/dr-do` and `/dr-qa` independently require a
  version-and-changelog update or a committed, task-bound release deferral for
  shipped framework behaviour changes. This batch records the explicit
  consolidated-release deferral without publishing a version. (TUNE-0206)

- **Plan-time seam-vs-integration boundary detector (`check-seam-integration-boundary.sh` + `seam-vs-integration-boundary` skill).** `/dr-plan` Phase 4 has mandated the seam-vs-integration boundary check for L3-L4 since it was introduced, but the mandate was **prose only** — no detector, no skill, nothing mechanical. This adds the missing tool half: a narrow, deterministic, **advisory** scanner that flags a backlog one-liner bundling a seam/contract concern (define a trait / interface / state machine / dispatcher in module X) with an integration/call-site concern (wire it into a CLI / call site / end-to-end path in module Y) — the shape whose integration half tends to surface as out-of-scope late and get deferred. `--line "<text>"` or `--task <ID>` (reads the one-liner from the backlog); `--report` prints the matched signal tokens per concern class. Exit 0 whether it flags or not so it never blocks a plan; `--strict` exits 3 for a caller that wants a hard signal. The two signal lists are documented as a **floor, not a ceiling** — a `PASS` does not discharge the planner's judgement, and because the gate is advisory both residual error modes degrade to "the planner decides", never to a wrong hard block. Wired at the existing `/dr-plan` mandate with a MANDATORY imperative cue, and the skill the verdict points at ships in the same change. +16 bats in `tests/check-seam-integration-boundary.bats`, two of them anti-decay wiring assertions. (TUNE-0543, relanding orphaned work per the closure programme)

- **Frontmatter-key mirror drift guard (`check-frontmatter-mirror.sh` + `frontmatter-key-registry.yaml`).** A machine-readable contract (a frontmatter key, flag, or gating directive) that is not mirrored to a human-readable surface adjacent to its call site decays silently: the key keeps gating behaviour while the prose that told a reader it exists is edited away, or vice versa. Existing checks do not cover this — `check-skill-frontmatter.sh` validates frontmatter *shape*, `check-frontmatter-english.sh` validates its *language*; neither knows what the surface is supposed to declare. New read-only two-pass guard, fed by a new shipped registry `dev-tools/rules/frontmatter-key-registry.yaml` (sibling of `fb-rules.yaml`, block-style YAML, depth <= 2, no anchors/flow): **P1 registry-completeness** — every live top-level frontmatter key on the instruction surface (`commands/`, `skills/`, `agents/`) is categorised, no `status: live` entry has vanished from that surface, and a `status: reserved` key does not appear live; **P2 mirror-presence** — for `mirror: required` entries carrying a `body_marker`, key and marker co-occur in **both** directions. `template`-surface entries are survey-only, not drift-gated. Wired by a new blocking workflow `.github/workflows/frontmatter-mirror.yml` that runs the guard against the shipped tree *and* its regression suite. +12 bats in `tests/check-frontmatter-mirror.bats`: six negative cases across both passes, a positive case against the real shipped tree, and an anti-decay wiring assertion. (TUNE-0543, relanding orphaned work per the closure programme)

- **Collision-safe task-prefix rename tool (`rename-task-prefix.sh` + anchored classifier).** The Rename Policy in `skills/datarim-system/task-identity-and-context.md` said "if renamed, update all references atomically" and shipped no way to do it, so a whole-prefix rename meant a hand-rolled `sed` sweep. A task token is indistinguishable by regex from a **homograph** — an unrelated identifier of the same shape, such as an architecture-decision-record number — and one blind sweep has already corrupted cross-references across a document set's rank-1 mandate links. The new tool classifies every `OLD-NNNN` token per line through a pure, offline, anchored classifier (`dev-tools/lib/prefix-rename-classify.py`, no third-party imports): an **exclude-anchor** substring protects a whole line, and for numbers listed as **collisions** a token renames only when an **include-anchor** is also present. Anchors are compared as literal substrings, never compiled as regex, so slash- and punctuation-bearing anchors are safe. Contract: **dry-run by default** (writes nothing, prints the plan), `--apply` to mutate, `--rename-files` to additionally `git mv` files named `OLD-NNNN-*`, `--verify` to re-scan and fail on half-rename residue; it never commits, pushes, or deletes outside a rename. Wired at the Rename Policy itself (a MUST, so an agent finds the tool instead of hand-rolling) and its suite added to the `dev-tools-lint` bats job. +8 bats including an ASCII-cleanliness assertion on the shipped surface and an anti-decay wiring assertion. (TUNE-0543, relanding orphaned work per the closure programme)

- **`/dr-auto` cross-runtime activation smoke (`check-dr-auto-cross-runtime.sh`), wired blocking.** The `/dr-auto` activation contract is meant to be runtime-agnostic — it rests on pure-bash primitives (a per-task marker file plus an explicit subagent auto-signal) rather than any Claude-Code-only hook — but nothing verified that claim mechanically, so a regression would only surface when someone dogfooded `/dr-auto` on Codex CLI or Cursor. The new gate asserts the three properties an operator would otherwise check by hand: (1) **activation** — `auto-mode-marker.sh reassert` writes a parseable marker whose effective path `resolve` reports, so the Question Suppression Ladder engages off the marker rather than off runtime identity; (2) **env-var independence** — `subagent-active` returns `active` for a matching task with auto-signal true and `non-auto` for false **with `DATARIM_AUTO_MODE` unset**, because a spawned Codex/Cursor subagent does not inherit the shell env var; (3) **hard-gate data** — `dev-tools/rules/fb-rules.yaml` declares a non-empty `hard_gated_actions` list, since hard-gated actions must never auto-execute on any runtime. Complements the existing `check-dr-auto-reassert-wiring.sh`, which lints the command spec's *prose* for a mandatory cue — this one exercises the *primitives*. Wired as a blocking `dr-auto-cross-runtime` job in `dev-tools-lint.yml`. +7 bats, one an anti-decay wiring assertion that also fails if the job is parked under `continue-on-error`. (TUNE-0543, relanding orphaned work per the closure programme)

- **Atomic task-ID claim closes the `/dr-init` TOCTOU race (`dr-init-id-lock.sh`).** `next-free-id.sh` is best-effort — `max+1` plus a read-only re-probe — so two concurrent `/dr-init` sessions can compute the same candidate and both pass every probe before either writes `tasks.md`. Three same-day ID collisions on one host traced to exactly that window. New helper `dev-tools/dr-init-id-lock.sh` makes the *claim* atomic: a session `mkdir`s `datarim/.locks/<TASK-ID>.init-lock`, so a second session's `mkdir` of the same marker fails (`mkdir`-based, no `flock` dependency — macOS-portable, matching the idiom in `append-init-task-qa.sh` and the plugin system). `acquire` exits 0 on claim, 1 on live collision (caller bumps and retries), 2 on usage error; `release` is idempotent; a marker abandoned by a crashed session is reclaimed after `DR_INIT_LOCK_TTL` (default 900s), bounding rather than wedging the ID. **Wiring, in this change:** `next-free-id.sh` now reads held markers as **claim surface 4** (both in the `max` computation and in `is_claimed`), so an in-flight claim is visible to a concurrent allocator; `commands/dr-init.md` Step 4 carries a MANDATORY `acquire` step between the helper call and the first artefact write, plus the matching `release`. +12 regression bats in `tests/dr-init-id-lock.bats`, two of which are anti-decay wiring assertions (the command spec must keep an imperative cue adjacent to the invocation; `next-free-id.sh` must keep reading the marker surface). Complements the read-only cross-instance advisory — that one reports duplication across sibling instances, this one prevents duplication within one. (TUNE-0543, relanding orphaned work per the closure programme)

- **Cross-instance ID-collision advisory at `/dr-init` (multi-instance probe scope).** The Step-4 ID-collision probe previously scanned only the single resolved `datarim/` instance, so a task ID already claimed in a *sibling* instance (a workspace root vs. nested `Projects/*/datarim/` instances, which universal area prefixes span) went unnoticed — the root cause of a prior 3-way collision. New read-only helper `dev-tools/scan-id-across-instances.sh` does a bounded scan of sibling `backlog.md`/`tasks.md` under the workspace root (pruning `.git`/`node_modules`/`.worktrees`/`*/code/datarim/*` template trees, excluding the current instance, matching only anchored entry lines so prose mentions are ignored) and reports same-ID hits as one advisory line. **Advisory / non-blocking** — exit 0 by contract; it never auto-bumps or gates `/dr-init`, since cross-instance duplication is a drift/confusion risk, not a silent-overwrite risk within this instance's `/dr-archive`. A scan-root + files-scanned banner goes to stderr for transparency. `commands/dr-init.md` Step-4 documents the new CROSS-INSTANCE branch (history-agnostic). +18 regression Bats. (TUNE-0270)

- **Brand-hygiene policy for absorbed external skills.** The `evolution` skill now carries a mandatory
  four-step contract (`## Pattern: Brand Hygiene for Absorbed External Skills` in
  `skills/evolution/SKILL.md`) that every task absorbing or porting an external MIT-licensed component
  must run: (1) attribute provenance in the CHANGELOG, (2) replace source brand cross-references with
  local Datarim equivalents post-merge, (3) drop external path-interop strings unless a dependency is
  declared, (4) enforce with the existing CI regression gate (`tests/test-absorption-brand-hygiene.bats`
  via `bats tests/`) and extend that gate's banned-marker set plus a golden-violation fixture for each
  newly absorbed source brand. Policy only — no runtime/gate change (the gate already shipped in
  TUNE-0151). (TUNE-0153)

- **Partial Milestone Closure Pattern (AAL milestones across child tasks).** New shipped-surface section in `CLAUDE.md` documenting how a single AAL milestone (`M{N}`, a group of `weakest_links`) is closed incrementally across two or more child tasks: the parent task-description `## Append-log` schema (partial- vs full-closure entries, the `✓ closed` / `✗ deferred` canonical status word set, `AAL bump deferred` line, cross-link to the closing child), the parent/child responsibility split (parent owns the ledger; only the last closing child performs the `current_aal` bump), and reopen-on-fallback semantics (revert the bump + tag `aal_gap`). The framework ships only the workflow contract and cross-links the ecosystem-owned AAL scale rather than restating it. Focused Bats (`tests/tune-0240-partial-milestone-closure.bats`, 8 cases). (TUNE-0240)

- **`/dr-init` ID-selection race-window hardening (atomic reservation).** `dev-tools/next-free-id.sh` now atomically reserves the selected task ID via a `mkdir` mutex under `datarim/.id-reservations/<ID>` *before* it prints the ID, closing the workspace-shared TOCTOU window between ID selection and the first artifact write (reflection-TUNE-0280 § 1) in which two parallel `/dr-init` sessions could both grab the same ID. `mkdir` is atomic on every POSIX filesystem (incl. macOS APFS), so of two concurrent sessions exactly one wins and the other auto-bumps; a fresh reservation is a 4th claim surface alongside archive/tasks.md/backlog.md. Fully reversible: markers self-expire after `DATARIM_ID_RESERVATION_TTL` seconds (default 1800; stale markers GC'd on the next selection so a crashed session never permanently burns an ID), are releasable via `next-free-id.sh --release <ID> <ROOT>`, and removable via `rm -rf`. Store is gitignored runtime state. Documented in `commands/dr-init.md` § ID-collision probe; 11 regression bats in `tests/tune-0285-id-reservation-race.bats` (two-session race, reservation-as-claim, stale reclaim, TTL env, `--release` incl. path-traversal rejection). (TUNE-0285)

- **Audit-log source-adapter + redaction layer for the fleet skill-evolution loop.** A third `source-adapter` (`plugins/dr-fleet-evolution/adapters/audit-log-adapter.sh`, after `archive` and `dr-dream`) reads the fleet audit stream (`stream:fleet:audit-log`) via a server-side Lua flatten and emits one eval-dataset record per entry through the shared source-adapter JSONL contract. Because audit reasons carry action traces (paths, hostnames, ssh targets, command fragments, secrets), every emitted string first passes through a new redaction layer (`plugins/dr-fleet-evolution/lib/redact.sh`, `redact_trace`) that replaces secrets/paths/network identifiers with placeholders — Security S1: sensitive material never reaches the external LLM. Redis is optional: the adapter self-gates (exit 0, empty stdout) when the broker is absent or unreachable. `evolution-loop.sh` now recognises `redis://` (broker) sources — expanding the whitelisted `DR_ORCH_REDIS_URL` and skipping the filesystem-existence check for them — and the adapter is registered in `source-adapters.conf`. +14 regression bats (adapter contract, outcome derivation, negative-redaction, env-gated skip, loop dispatch).

- **Interactive task-spec wizard (`/dr-wizard` + `wizard` skill + `dev-tools/lib/wizard-state.sh`).** Evolves the linear discovery -> `/dr-prd` chain into a guided, one-question-at-a-time, tree-drilling interview that co-authors a PRD WITH the operator. The pure-bash state engine persists an append-only JSONL event log per task (`datarim/wizard/<TASK-ID>.wizard.jsonl`) whose current state is a projection over events — resumable by replay, branchable by a derived drill-stack. Operators can drill into a hard sub-question in a nested side-thread and pull the conclusion back WITHOUT a manual session_id (context is captured as qid references, not copies, and written back to the parent question on pop), convene a consilium on demand, and mark mid-flow re-scope via `research_dirty`/`plan_dirty` flags (dirty-flag tracking only in v1 — the re-plan stays operator-confirmed). A knowledge/dependency graph of the discussion is emitted to `datarim/wizard/<TASK-ID>.graph.jsonl` as a tracker ingestion contract, with node labels redacted at the outbound sink boundary (S1). `/dr-prd` gains a finalized-gated, idempotent consume-hook that reads a completed wizard artefact instead of a fresh discovery interview; the plain path is unchanged when absent. The wizard skill is a thin orchestrator composing `discovery` + `consilium` — it never forks their prompting. Security: S9 injection gate (escape `\`/`"`/TAB, reject LF/CR/other C0/DEL), qid/node-id + enum allowlists, S5 path containment (TASK-ID regex, symlink-target refusal, mkdir-lock append). 21 bats (`tests/wizard-state.bats`) incl. an 8-case security matrix + a `validate` integrity op (balanced drill push/pop, monotonic seq, known kinds, edges reference nodes) run as a bats invariant and a consumer-entry gate. Consumer CLI/TUI frontends and tracker graph integrations can consume these artifacts. (TUNE-0390)

### Changed

- **Coworker-delegation mandate now exempts vetted architectural creative-docs.** The written policy (`templates/coworker-delegation-fragment.md`) lagged the already-built, already-tested runtime enforcement: `coworker-hook-guard.sh` silently allows a `creative-*.md` whose basename matches a glob in `coworker-delegation-exempt.patterns`, but the mandate text listed "design docs" as unconditionally MANDATORY and § Exempt named only archive/reflection. That gap forced a pointless "write verbatim" delegation of an in-cycle-vetted architectural doc (spec ≈ final text, zero token saving, paraphrase risk on vetted IPs) instead of the opt-in glob path the hook already offers. § Exempt gains a **"Vetted architectural creative-docs"** clause — framed as *transcription-not-generation*, same rationale as the archive/reflection exempt — gated on a 4-condition conjunction (records a decision not a first-time exploration; facts vetted in-cycle; facts correctness-critical; spec ≈ final text). The clause states plainly that the conditions **govern eligibility** (semantic, unobservable by the hook) while adding a basename glob to `coworker-delegation-exempt.patterns` merely **enacts** it; that task-named docs miss the keyword defaults by design and need a deliberate per-doc glob; and that neither broadening the default globs nor a Bash-heredoc bypass is a sanctioned path. No hook behavior change; existing bats (`test-coworker-hook-guard-write-protected.bats` V-1..V-8) remain authoritative. Design via 3-lens consilium (policy-integrity / delegation-economics / enforcement-consistency). (TUNE-0367)

- **Secrecy-aware `/dr-init` project-init scaffolding (Class B contract change).** When the operator brief carries a secrecy signal — an explicit `secrecy: <domain>` annotation or a secret-core keyword (secret/proprietary algorithm, encoding scheme, compression mechanism) — project-init now scaffolds in **secrecy-aware mode**: it writes the mechanism-bearing reference stub (`documentation/reference/architecture.md`) with `[REDACTED — see CLAUDE.md § Secrecy]` placeholders, forbids populating the public Diátaxis surface / `README*` with mechanism lexicon, and emits a `## Secrecy` block (declaration + README-tolerant grep gate) into the project CLAUDE.md **at scaffold time** rather than as a post-hoc fix. The non-secret scaffold path is byte-identical to before. Closes the scaffold-leak pattern (precedent: consumer review QA blocker, where the scaffold committed the full mechanism into a public reference stub before secrecy was codified). The template gate resolves README via `find … -name 'README*'` so an absent README is graceful (reflection minor-lesson #1: a bare `grep … README*` errored). Surface: `skills/project-init/SKILL.md` (new Step 4.5), `templates/project-docs-stubs.md` (secrecy-aware architecture variant), `templates/project-claude-md.md` (conditional `## Secrecy` block), `commands/dr-init.md` (secrecy-signal note). New regression `tests/tune-0422-secrecy-aware-scaffold.bats` (11 cases). (TUNE-0422)

### Fixed

- **The release ledger and the version file no longer disagree.** `VERSION` read 2.59.0 while the newest CHANGELOG release header was `[2.53.0]` — six releases of drift. Root cause: the version was bumped in the framework version header six times without a matching CHANGELOG section being cut, while entries kept accumulating in `[Unreleased]`. The reconstruction is exact rather than approximate: per-version boundaries are recoverable from the version header's own commit history, the history is linear (squash-merge, zero merge commits), and the derived ranges partition all 158 commits in the window with zero orphans. The 40 `[Unreleased]` entries were **not** all pending-release content — `git blame` attributes them across 34 commits spanning 2.54.0 to 2.60.0, so each was redistributed to the version that introduced it (2.54.0×10, 2.55.0×1, 2.56.0×1, 2.57.0×1, 2.58.0×3, 2.59.0×4, 2.60.0×20). Nothing was invented: the six reconstructed sections carry an explicit note that they were cut retroactively and list only the entries that were actually authored, not the full commit set. Redistribution was performed programmatically and verified byte-exact — all 210 entries identical before and after, zero lines lost. (TUNE-0558)

- **Recovered two pieces of documentation lost when three duplicate reland PRs were closed.** Three gates were relanded twice in parallel on 2026-07-30 — once by the orphaned-gate triage and once by the closure task — and the triage's PRs merged first, so #281 / #284 / #287 were closed. A file-path comparison said nothing was lost (every path they touched exists in `main`), but a **content** comparison against those branches found two deltas the merged PRs never carried: (1) `dev-tools/README.md` § Runtime consumers had no row for `check-frontmatter-mirror.sh`; on inspection **all six** tools landed by the triage were missing from that 35-row catalogue, so all six rows are added here, each naming the real invoker (command step, workflow job, or skill section) rather than a generic description; (2) `documentation/how-to/multi-runtime.md` lost the operator-facing § "Cross-runtime `/dr-auto` smoke" — the how-to that tells an operator to run `check-dr-auto-cross-runtime.sh` **from a Codex CLI or Cursor shell** and explains what its three assertions mean. Recovered with one correction: the CI wiring is now a blocking `dr-auto-cross-runtime` job, not the advisory arrangement the closed branch described. #287 carried **zero** branch-only lines and needed no recovery. The two remaining deltas in #281 (a task-ID-bearing provenance header and a pre-skill-layout `skills/cta-format.md` path) are deliberate improvements in `main` and were **not** reverted. (TUNE-0543)

- **Cross-KB digest AC-6 determinism assertion no longer flakes (1 run in 4).** The "global newest-first across KBs, stable on repeat" case compared two unpinned invocations byte-for-byte, but the per-KB status block reports `mtime age Ns` derived from `date +%s` — so two runs straddling a second boundary differed in that field alone. Measured 3 failures in 12 runs of the isolated case; the tool itself is byte-stable (8 consecutive invocations with fixed inputs produced one sha256). The comparison now pins the tool's documented `--now` freshness hook, so the assertion tests ordering stability — the property AC-6 exists to pin — instead of wall-clock luck. 24/24 stable across repeated full-suite runs. (TUNE-0543)

- **`bats tests/ (full)` un-redded on `main`: bare `dev-tools/` reference in the new seam skill.** `skills/seam-vs-integration-boundary/SKILL.md:30` invoked the advisory scanner as a bare relative `dev-tools/check-seam-integration-boundary.sh`, which CLAUDE.md Critical Rule 4's corollary forbids on the shipped instruction surface — a bare path resolves against the agent's cwd and breaks in any consumer project whose cwd is not the framework repo. `dev-tools/check-dev-tools-path-convention.sh` detects exactly this, and its `live framework repo passes` case turned `bats tests/ (full)` red the moment the skill landed. Now qualified with `${DATARIM_RUNTIME:-$HOME/.claude}/` and given a `# noshellcheck-extract` marker (the block carries a `{TASK-ID}` placeholder). Self-inflicted by the same task that shipped the skill: the pre-merge check ran `task-id-gate`, `stack-agnostic-gate`, `check-skill-layout`, `check-skill-frontmatter`, `check-skill-sibling-refs`, and `check-doc-refs`, but not `check-dev-tools-path-convention.sh` — a gap now closed for future relands by running that detector on any new shipped markdown that names a `dev-tools/` script. (TUNE-0543)

- **`/dr-init` no longer hard-fails for framework tasks on a default-umask host.** The version-accountability pair guarded the *repository root* with `trusted_directory()` — the predicate written for the record directory it creates, which additionally forbids the group-write bit. With the common `umask 0002` every checkout is mode `775`, so `capture-framework-version-baseline.sh` exited 2 with `error=unsafe_repo` on a normal clone; and because `commands/dr-init.md` Step 4.65 declares "exit 1 or exit 2 is a hard INIT failure for a framework task", `/dr-init` was blocked outright for every Datarim framework task on such a host. Reproduced on the declared execution host against the canonical checkout (mode `775`). The existing suite did not catch it because its setup does `chmod 755 "$REPO"`, so the fixture never had the real-world mode. The repo root is only ever **read** (through `git`), so it now uses the same guarantee already applied to `$workspace` in these scripts — owned by us, not a symlink, not world-writable — via a named `safe_repo_directory()`. The stricter no-group-write rule still guards `datarim/.auto/version-accountability/<task>/`, which is created `chmod 700`. +3 regression bats: `775` accepted, `777` still rejected, and the record directory's stricter guarantee pinned. (TUNE-0543)

### Security

- **Personal identifiers removed from the shipped surface.** A pre-release sweep of this public repository found the operator's name, macOS username, internal machine names and routable IP addresses in tracked files — including three `/Users/<user>/…` paths in `CLAUDE.md` itself. Fixed in-tree: ten `datarim/tasks/*-init-task.md` files were untracked (by contract these hold the *verbatim operator brief*, i.e. personal data by construction, and every one carried a populated `operator:` field); a personal home path in a tracked task-description was replaced with `$HOME`; the `dr-orchestrate` plugin manifest's `author:` was changed from a personal name to the project attribution already used in `LICENSE`; and the reference-consumer pointers in `CLAUDE.md` now use a `<consumer-workspace>` placeholder. `.gitignore` gained `datarim/tasks/*-init-task.md`, `insights/` and `*.env`, each verified with `git check-ignore` — closing a real contradiction, since the framework documented all three as ignored while none of them were. (TUNE-0558)

## [2.59.0] — 2026-07-30

> _Reconstructed retroactively during the 2.60.0 release audit._ This version was bumped in the framework version header but never cut as a CHANGELOG section at the time. The entries below are the ones that were authored against it, recovered by attributing each `[Unreleased]` entry to the commit that introduced it. 27 commits landed in this range; the entries listed are those that carried a changelog entry, not the full commit set. Provenance and zero-orphan proof: `dev-tools/release-ledger-report.sh`.

### Added

- **S11 — untrusted-content boundary review gate (security-baseline).** A new rule cluster makes a DISTINCT adversarial security review a MANDATORY pre-merge gate whenever a change implements or modifies a boundary where untrusted bytes enter an LLM context (retrieved KB/RAG documents, fetched web/tool output, user files, any external corpus rendered into a prompt / system message / tool result a model reads). **CI-green alone does NOT clear it:** the S1–S10 automated jobs (`shellcheck`/`bandit`/secrets/supply-chain/`markdown-policy`) do not model prompt-injection semantics. The review is findings-only, run by a reviewer in a context separate from the implementer, and MUST probe six dimensions — fence-escape, nonce-predictability, trust-class cross-promotion, provenance-forgery, size-guard-bypass, fail-open. It maps to `skills/self-verification/SKILL.md` Layer 3 native-runtime dispatch (a new § Mandatory trigger drives it), and its verdict is cited at `/dr-qa`/`/dr-compliance` before merge. Standing evidence that CI-green is insufficient: consumer review's injection-fence review surfaced three L1 hardening items every CI check had passed over (incomplete cross-family role-marker denylist incl. Llama-3/Gemma/Anthropic, UTF-8 mid-codepoint panic, unbounded cache-key range). Wired into `security-baseline` (§ S11 + Quick reference + title bump to S1–S11), `self-verification` (§ Mandatory trigger + cross-reference), and CLAUDE.md § Security Mandate (rule-cluster bullet + S1–S11 pointer). +12 regression bats in `tests/security-s11-untrusted-boundary-gate.bats`. (TUNE-0515, from consumer review Phase-E / consumer review)

- **Canon->cache regeneration for the execution-host map (`check-execution-host-drift.sh --fix`).** The machine-local `~/.claude/local/config/execution-hosts.yml` map that the runtime guard consults was hand-maintained, so a stale/missing map degraded to fail-open and let `/dr-*` run locally even where a `required_host` binding exists. The drift script's header already declared a `--fix` that "regenerates the local map FROM canon — never the reverse", but the arg parser never implemented it. `--fix` now upserts the binding for `--space` FROM `spaces/<space>/space.yml § execution` and stamps `synced_at=now`, making the cache a *derived* artefact. Semantic split: **canon owns host identity** (required_host, host_aliases, tailscale_ip, ssh_user, default_agent, allowed_agents), **the cache owns the machine-local `workspace` path** — `--fix` refreshes the canon-owned fields, preserves the existing binding's `workspace`, and only needs `--workspace` when creating a brand-new binding (fallback: canon `.space.local_repo_path`). Creates the map skeleton when absent; other spaces' bindings and top-level keys are left untouched; idempotent. +8 regression bats in `tests/datarim-doctor-execution-drift.bats` (create, idempotent, workspace-preservation, canon-wins, other-binding isolation, missing-canon, unresolvable-workspace, usage). (TUNE-0505)

- **Execution-host routing resilience: SessionStart drift-warning, intent-aware fail-closed, and a raw-git guard shape.** Three hardenings of the machine-local execution-host mandate (`/dr-*` stages run on the space's `required_host`, never locally). (1) `dev-tools/session-execution-drift-warn.sh` (NEW) — a SessionStart ADVISORY that, for the current workspace's governing space (derived from `spaces/registry.yml` `role: root-managing`, never hardcoded), reports canon↔cache drift/staleness/missing-cache in one line and suggests `check-execution-host-drift.sh --fix`; it never blocks and always exits 0. Symlinked by `install.sh` (`setup_session_drift_warn_symlink`); the machine registers it in its own `~/.claude/settings.json` SessionStart matcher. (2) A canon-fallback resolver in `dev-tools/lib/execution-host.sh`: `eh_canon_space_for_root`, `eh_lookup_binding_canon`, `eh_canon_mandate_present` (yq-free), `eh_classify_intent`, and `eh_decision_intent(root, map, intent)`. When the machine-local cache has no binding, the resolver reads the space's committed `space.yml § execution` directly, so "unconfigured" now means "canon truly has no execution mandate" (fail-open) rather than "cache absent on a host that should be gated". This fixes the on-host trap (cache routinely absent on the execution host → canon resolves on-host → allow) AND makes the flip to fail-CLOSED safe: mutating intent whose host cannot be resolved (yq absent / map malformed while a mandate exists) is denied, read-only intent stays fail-open throughout, and the pure `eh_decision` (0/10/3) is left byte-for-byte unchanged (its 16 unit tests do not regress). (3) The machine-local guard `dev-tools/datarim-exec-guard.sh` (in the workspace repo) now classifies read-only vs mutating intent, routes through `eh_decision_intent`, and additionally catches raw branch/worktree-creation shapes that carry no `/dr-*|claude|codex` token — `git checkout -b`, `git switch -c`, `git worktree add` — when off-host; plain `git commit`, plain branch switches, and all read-only git are deliberately excluded to avoid breaking the operator's own (off-host) close-out commit flow. New/extended Bats: `execution-host.bats` (+19), `session-execution-drift-warn.bats` (NEW, 5), and the guard's `datarim-exec-guard.bats` (+13). (TUNE-0507)

### Changed

- **`/dr-quick` off-host routing now distinguishes read-only vs mutating intent.** The fast-lane's § EXECUTION HOST step 3 previously treated EVERY off-host (exit 10) QCK as observational — it always proceeded LOCALLY read-only and never dispatched, so a MUTATING `/dr-quick` (edits files / switches branches / writes the archive) ran on the operator's Mac, violating the dev-server-first mandate. Step 3 now splits the verdict: a genuinely read-only QCK (a lookup / "where is X") stays LOCAL and surfaces the delegation directive as information only (the "dispatching an observational command to the very host the laptop is meant to monitor buys nothing" rationale is preserved), while a mutating QCK AUTO-DISPATCHES to `required_host`, mirroring the `commands/dr-do.md` § EXECUTION HOST AUTO-DISPATCH contract sub-points a–e without weakening its fail-closed guards (RUN-vs-INSPECT, has-session attach-not-relaunch, host-key-pinned target integrity + bare-task-id payload, exit-10-two-outcomes fail-CLOSED, read-only monitor). Because a QCK's intent is only settled at the fast-lane's Step 5, the block states the dispatch decision is deferred/re-evaluated once intent is known and adds an intent-flip guard so a lookup-turned-mutation dispatches before any local mutation (or STOPs+reports) rather than slipping through locally. Contract text + doc-contract bats (`tests/dr-quick-exec-host-dispatch.bats`) only. (TUNE-0506)

## [2.58.0] — 2026-07-22

> _Reconstructed retroactively during the 2.60.0 release audit._ This version was bumped in the framework version header but never cut as a CHANGELOG section at the time. The entries below are the ones that were authored against it, recovered by attributing each `[Unreleased]` entry to the commit that introduced it. 5 commits landed in this range; the entries listed are those that carried a changelog entry, not the full commit set. Provenance and zero-orphan proof: `dev-tools/release-ledger-report.sh`.

### Added

- **Fail-closed public repository boundary and GitHub Actions execution evidence gates.** New read-only helpers verify an exact allowlisted Git tree plus all reachable history against redacted policy, live secret scanning, and complete hosted-surface evidence, and distinguish an actually executed successful required job on the exact SHA from no-execution, pending, failed, mismatched, or indeterminate evidence. Planning, compliance, and archive commands now require these gates when their trigger conditions apply. A focused Bats matrix covers clean and adversarial paths.

### Fixed

- **Deploy-class classifier fails loud instead of fail-open on caller/IO errors.** Two pre-existing paths in `dev-tools/check-deploy-class.sh` silently resolved to exit 1 ("not deploy-class / gate SKIP"): a flag given without a value crashed `shift 2` under `set -eu`, and an existing-but-unreadable task-description masked grep's read error inside the no-pipefail pipeline. Both now exit 2 (usage error) with a stderr message; +2 regression bats cases (the unreadable-file case skips under a root test runner, where permission denial is not enforceable). (TUNE-0498)

- **Deploy-class classifier no longer arms on negated prose.** `dev-tools/check-deploy-class.sh` matched deploy-surface indicator tokens as substrings anywhere in the task description, so narrative disclaimers ("this task does NOT touch <unit-manager>") falsely armed the `/dr-archive` Step 0.4 Prod-Merge Gate on non-deploy tasks. `matches()` now filters indicator hits through a negation-marker line filter (RU verb stems with explicit `[Нн][Ее]` character-class for C-locale safety + EN "does not touch"/"doesn't touch"; deliberately minimal and fail-safe — unmatched phrasings leave the gate armed). The `--changed-paths` surface is unaffected (path lists carry no negation prose), and a line mixing a negation marker with a real deploy fact is a pinned, documented per-line limitation. +5 regression bats cases in `tests/dr-deploy-class-detector.bats`. The sibling `network-exposure-gate.sh` needed no change — it reads only YAML frontmatter and never scans prose. (TUNE-0497)

## [2.57.0] — 2026-07-15

> _Reconstructed retroactively during the 2.60.0 release audit._ This version was bumped in the framework version header but never cut as a CHANGELOG section at the time. The entries below are the ones that were authored against it, recovered by attributing each `[Unreleased]` entry to the commit that introduced it. 1 commits landed in this range; the entries listed are those that carried a changelog entry, not the full commit set. Provenance and zero-orphan proof: `dev-tools/release-ledger-report.sh`.

### Changed

- **Off-host delegation is now autonomous (no operator round-trip).** The `/dr-*` Step-0 EXECUTION HOST contract previously told an off-host agent to "emit a delegation directive and STOP"; it now AUTO-DISPATCHES for mutating pipeline stages + the autonomous driver (the `required_host` binding is the operator's standing authorization and dispatch is reversible transport, with irreversible steps hard-gated on the remote agent), while read/utility stages stay local and never dispatch. Guards (3-way consilium): has-session attach-not-relaunch; host-key pinning replaces the removed human eyeball on the SSH target; exit 10 has exactly two outcomes (remote dispatch or STOP+report -- local execution is never an outcome, corrupted-map-under-exit-10 fails closed); bare-task-id payload only; read-only monitor with a 90s first-status deadline + single re-send + FAILED-LAUNCH escalation (no silent re-dispatch); hard-gates escalate as an option index, never proceed-on-silence. Contract text only in this release; the shared-fragment extraction, host-key/audit helper, and CI leak-gate are a Class-B follow-up.

## [2.56.0] — 2026-07-15

> _Reconstructed retroactively during the 2.60.0 release audit._ This version was bumped in the framework version header but never cut as a CHANGELOG section at the time. The entries below are the ones that were authored against it, recovered by attributing each `[Unreleased]` entry to the commit that introduced it. 1 commits landed in this range; the entries listed are those that carried a changelog entry, not the full commit set. Provenance and zero-orphan proof: `dev-tools/release-ledger-report.sh`.

### Added

- **Branch-integration floor (`branch-integration-guard` PreToolUse hook).** Hard-blocks any direct merge/push of an integration branch (`dev`/`develop`/`integration`/...) into a protected branch (`main`/`master`/`trunk`/...); the only path to a protected branch is feature branch -> pull/merge request. Injection-resistant (reads only the structured command; heredoc/quoted bodies stripped; no env var, flag, or in-band text disables it), fails closed on ambiguous HEAD. Blocks `git merge/push/rebase` integration->protected shapes incl. force refspecs and the compound `checkout main && merge dev`; read-only look-alikes and reverse pulls (`git merge main`) pass. Widen/narrow the branch sets via `~/.claude/local/config/branch-integration-guard.conf`. Symlinked by `install.sh`, registered on the Bash matcher. 33 regression bats. Documented in CLAUDE.md / security-baseline S10 + finishing-a-development-branch.

## [2.55.0] — 2026-07-14

> _Reconstructed retroactively during the 2.60.0 release audit._ This version was bumped in the framework version header but never cut as a CHANGELOG section at the time. The entries below are the ones that were authored against it, recovered by attributing each `[Unreleased]` entry to the commit that introduced it. 1 commits landed in this range; the entries listed are those that carried a changelog entry, not the full commit set. Provenance and zero-orphan proof: `dev-tools/release-ledger-report.sh`.

### Added

- **Dispatch monitoring layer (TUNE-0490 Phase 2).** A delegated agent now writes a synced heartbeat status file `datarim/runtime/<TASK-ID>.status` (via `dev-tools/lib/heartbeat-status.sh`), and the laptop-side monitor reads it to disambiguate a bare remote tmux prompt. `dev-tools/classify-pane.sh` joins pane liveness with status freshness into a read-only verdict (RUNNING / AWAITING / STALLED / DONE / DEAD-ORPHAN / HOLD) with safety invariants — awaiting_operator is never reaped, a live child blocks DEAD-ORPHAN, and DEAD-ORPHAN requires >=2 consecutive stale probes. `dev-tools/dispatch-digest.sh` aggregates all status files into one report (text or JSON), pinning actionable states first and flagging `SYNC STALE` so a stale-synced task is never falsely reported as done. Framework-only; the answer/kill-session dispatch verbs and the OpsBot/Telegram relay remain operator-gated live-host work.

## [2.54.0] — 2026-07-14

> _Reconstructed retroactively during the 2.60.0 release audit._ This version was bumped in the framework version header but never cut as a CHANGELOG section at the time. The entries below are the ones that were authored against it, recovered by attributing each `[Unreleased]` entry to the commit that introduced it. 77 commits landed in this range; the entries listed are those that carried a changelog entry, not the full commit set. Provenance and zero-orphan proof: `dev-tools/release-ledger-report.sh`.

### Added

- **`dev-tools/lib/execution-host.sh`** _(NEW)_ — shared, framework-native execution-host resolver
  library (sourceable, no side-effects on source). One resolver, two consumers: the new Step-0
  "EXECUTION HOST" block in executional `/dr-*` commands (`dr-init`, `dr-prd`, `dr-plan`, `dr-design`,
  `dr-do`, `dr-qa`, `dr-compliance`, `dr-archive`, `dr-auto`, `dr-next`, `dr-quick`) and the
  machine-local PreToolUse guard (`dev-tools/datarim-exec-guard.sh`, outside this repo — refactored
  to `source` this library and call `eh_decision`, with a fallback to its embedded Phase-1 logic
  when the library is not yet installed on a given machine). Contract: `eh_resolve_workspace_root`,
  `eh_lookup_binding`, `eh_host_match`, `eh_decision` (exit 0 unconfigured/on-host, exit 10
  off-host/delegate, exit 3 fail-closed on malformed YAML). New unit tests
  `dev-tools/tests/execution-host.bats` (16 cases). Phase 2 of the TUNE-0471 hybrid execution-host
  design (Phase 1 shipped the machine-local guard + dispatch client). (TUNE-0472)

- **`/dr-*` Step-0 "EXECUTION HOST" contract** — after the existing RESOLVE PATH step, each
  executional command now sources `dev-tools/lib/execution-host.sh` and calls `eh_decision`,
  emitting a `dev-tools/datarim-dispatch.sh` delegation directive on an off-host verdict and
  otherwise proceeding unchanged (fail-open when unconfigured). Cooperative soft layer; the
  machine-local PreToolUse guard remains the hard floor. (TUNE-0472)

- **`scripts/datarim-doctor.sh` `--local` flag** — official local-repair mode (operator amendment):
  documents and audit-logs that the doctor may run on the control machine even inside a bound
  workspace (already permitted as a Phase-1 guard exemption). When no `--scope` is given explicitly,
  `--local` defaults `SCOPE` to the new `execution` scope; an explicit `--scope` is never overridden.
  (TUNE-0472)

- **`dev-tools/check-execution-host-drift.sh`** _(NEW)_ — standalone execution-host drift validator
  (`--check`/`--report`) comparing canon `spaces/<space>/space.yml § execution` against the
  machine-local `~/.claude/local/config/execution-hosts.yml` binding for the same space, plus TTL
  staleness (map older than 90 days by `synced_at` or file mtime). Canon always wins; the script
  only reports, it never rewrites `space.yml`. `scripts/datarim-doctor.sh`'s new `execution` scope
  only invokes this script and aggregates its findings — the comparison logic itself lives entirely
  in the standalone tool, per the framework's Validation Discipline (orthogonal concerns, orthogonal
  tools) rather than growing another branch inside the doctor's migration logic. New tests
  `tests/datarim-doctor-execution-drift.bats` (15 cases, covering both `--local` and the drift scope).
  (TUNE-0472)

- **`skills/testing/live-smoke-gates.md` § Gate 8: Recorded-Fixture Tests for HTTP Wrappers** — new subsection mandating that thin HTTP wrapper clients capture one real response into a consuming-project fixtures doc (`datarim/tasks/<TASK-ID>-fixtures.md`) before implementation, that the wrapper's spec include at least one integration-style test asserting against that recorded response (not a synthetic stub), and that the spec decode/validate through the real schema so a response-shape drift fails the test. Routing hints updated in `skills/testing/SKILL.md`. Site sync (`datarim.club/data/skills/testing.php`, EN+RU) deferred as an explicit cross-repo follow-up — out of scope for this repo. (TUNE-0162, source: consumer review § Class A Proposal 2)

- **`/dr-doctor` `wiki/_raw_/` semantic-orphan check** — new advisory-only pass (`scan_wiki_raw_orphans`,
  scope `all`) flags a file whose basename shares no token (≥4 chars, alnum-only) with the first 300 bytes
  of its content — a signal of an accidental paste into the wrong file. Report-only; `--fix` does not touch
  `wiki/_raw_/`. Class A evolution proposal from a consumer review Proposal 2 (approved
  2026-05-07). New regression test `tests/tune-0121-wiki-raw-orphan-check.bats` (6 cases). (TUNE-0121)

- **`templates/legacy-hardware-probe-checklist.md`** _(NEW)_ — 7-step probe checklist for legacy embedded
  Linux integrations (CPU architecture, `/dev/net/tun`, free RAM, OpenSSL PBKDF2 support, BusyBox applet
  availability, cron spool permissions, machine-identity sources). Run before committing to an architectural
  approach in `/dr-plan` — replaces speculative toolchain assumptions with a 30-minute probe. Class A
  evolution proposal from a consumer review (approved 2026-05-08). New regression test
  `tests/tune-0133-legacy-hardware-probe-checklist.bats` (5 cases). (TUNE-0133)

- **`/dr-plan` Step 6.5 History-agnostic runtime-body probe** — shifts the history-agnostic gate (task-ID-provenance rejection on shipped `skills/` / `agents/` / `commands/` / `templates/` bodies) left from `/dr-qa` and `/dr-compliance` to plan review, before approve. When Implementation Steps name a framework runtime body as an edit/create target, the planner dry-runs `scripts/task-id-gate.sh` against the plan's cited paths and any example text it will ship, and resolves every cited path through the `skills/plan-path-validator/SKILL.md` exists + deprecation ladder — reusing both existing gates rather than re-deriving them. Adds a Transition Checkpoint item and a `commands/dr-plan.md` plan-time trigger to `skills/evolution/history-agnostic-gate.md`. New regression test `tests/dr-plan-step-6-5-history-agnostic-probe.bats` (8 cases). (TUNE-0283)

- **`install.sh --with-claude` syncs the coworker-delegation fragment into the operator's `$CLAUDE_DIR/CLAUDE.md`** — mirrors what `--with-codex`'s `generate_codex_agents_manifest` already does for the Codex runtime, but for Claude's personal (hand-maintained, not framework-owned) `CLAUDE.md` only the block between `<!-- coworker-fragment:begin -->` / `<!-- coworker-fragment:end -->` sentinels is replaced — everything else in the file is preserved byte-exact. Idempotent (unchanged fragment + re-run = no write); fail-soft when sentinels are absent (prints the one-time opt-in recipe, does not touch the file) or when `CLAUDE.md` itself does not exist (install.sh never creates or reformats an operator's personal file). New regression test `tests/install-tune-0318-claude-fragment-sync.bats` (7 cases: inject, idempotent re-run, content-change re-sync, sentinel-absent fallback, missing-file fallback, dry-run no-op, missing-fragment-source no-op).

### Changed

- **Repo-root installer scripts scrubbed of task-ID citations** — `install.sh`/`update.sh`/`validate.sh` carried ~30 inline `TUNE-NNNN` provenance citations in comments (the history-agnostic gate already covers `skills/`/`agents`/`commands`/`templates`, not the root shell installers). Citations replaced with the version anchors already present alongside most of them (`v1.17.0`/`v1.20.0`/`v2.15.0`), or generic phrasing where no anchor existed. Two occurrences are intentionally untouched: the single-file backup suffix and the Codex `.system/` backup glob are literal on-disk naming tokens matched against backups already created by prior installer runs — renaming them would break restore compatibility. New regression test `tests/no-task-ids-in-shipped-shell.bats` (6 cases) pins both the cleanup and the two exemptions.

## [2.53.0] — 2026-07-10

### Added

- **Automatic post-step Self-Verification Hook wired into `/dr-prd`, `/dr-plan`, `/dr-do`** — after every pipeline stage the command now runs the tri-layer self-verification contract automatically (the pipeline-integrated counterpart of manual `/dr-verify`), reusing `skills/self-verification/SKILL.md`. Complexity-tiered dispatch: L1 tasks skip the hook (skill overhead exceeds value), L2 runs the deterministic Layer 1 floor plus a single peer-review agent, L3/L4 add the 3-parallel native dispatch (reviewer / tester / security). Advisory and findings-only by default (`DATARIM_VERIFY_HOOK_MODE=hard` opt-in makes a floor `BLOCKED` verdict flip the CTA to FAIL-Routing); kill switch `DATARIM_DISABLE_VERIFY_HOOK=1`. Unblocked by the TUNE-0137 R-5 v2 prospective-dogfood gate (`rate_per_5_tasks=23.10 ≫ 1.0`, `decision_hint: spawn automated post-step hook`). New wiring test `tests/command-verify-hook.bats`. (TUNE-0138)
- **Coworker type-signature mirror guard** — `skills/coworker-context` § Type-Signature Mirror Guard + `scripts/check-coworker-canonical-mirror.sh` linter: when a coworker draft cites types/variants from a canonical source, the spec must carry a verbatim canonical block, an exact-mirror instruction, and a post-generation regex-grep pass. Prevents fabricated type signatures. (TUNE-0248)
- **`skills/fleet/SKILL.md` router entry** added (the five level fragments l1–l5 previously had no top-level SKILL.md), fixing the `check-skill-layout` failure. (TUNE-0160)

### Fixed

- **Coworker `write --context` file-type gate documented accurately** — the delegation fragment previously claimed write paths had no allowlist; corrected to describe the `--context` code-gate (needs `--allow-code`/`COWORKER_ALLOW_CODE=1`), the `--target`-only exemption, and the self-recursion doc-generation workaround. (TUNE-0261)
- **Framework version accountability.** `/dr-init` now pins an immutable
  repository baseline, while `/dr-do` and `/dr-qa` independently require a
  version-and-changelog update or a committed, task-bound release deferral for
  shipped framework behaviour changes. This batch records the explicit
  consolidated-release deferral without publishing a version. (TUNE-0206)

- **`/dr-orchestrate` context-window self-clearing.** Default-off Claude Code
  and Codex adapters now checkpoint the active task description and completed
  snapshot phase before fixed `/compact` or `/clear` instructions, then use
  snapshot-first `/dr-next` continuity. Exact taught labels remain data-only;
  same-UID runtime trust requires explicit opt-in. No release or version change
  is made in this accumulated batch. (TUNE-0167)

## [2.52.0] — 2026-07-10

### Added

- **`/dr-orchestrate` Phase 3 confirmed auto-learning.** Successful trusted resolutions can emit an actor/session-bound `Save as rule? [Y/N]` callback. Affirmative one-time callbacks persist exact learned matches with 24-hour re-validation and an immutable seven-day TTL; learned actions remain subject to per-space policy and the Supreme-Directive hard-gated floor. This batch does not change release or plugin versions. (TUNE-0166)

- **New Reference skill `image-prompting`** — a reusable playbook that turns a content brief into a precise, repeatable prompt for instruction-following image generators (the gpt-image family and equivalents): blog/article covers, video thumbnails, social-post images, illustrations, infographics/diagrams, logo marks, and edits of existing images. Covers the full method — intake → spec → prompt → verify loop, prompt anatomy, composition, style/medium, camera/lens, light, mood, palette, text-in-image constraints, negative constraints + invariants, native aspect/size handling, iterative refinement, plus a `prompt-templates.md` fragment with nine fill-in-the-blank templates and a ship-readiness verification checklist. Wired into the `writer` and `editor` agents (load-when-needed) and the agent↔skill dependency visual map. Completes the deferred merge of TUNE-0466 (skill authored + archived COMPLIANT, branch merge was an outstanding operator action). (TUNE-0466, TUNE-0480)

### Changed

- **Skill registries synced to 60 skills** (`CLAUDE.md`, `README.md`, `documentation/reference/skills.md`) with the "supporting fragment directories" count corrected to 13 and an inline definition. (TUNE-0466, TUNE-0480)

### Fixed

- **English-only shipped surface passes cleanly.** Canonical Russian schema/section names and operator-output tokens cited verbatim in `skills/expectations-checklist/SKILL.md` and the RU TTS-normalization examples in `skills/publishing/SKILL.md` (a content-work skill) are now wrapped in `allow-non-ascii` markers, so `check-body-english.sh` reports PASS across the whole `commands`/`skills`/`agents` surface without relying on the validator's advisory tolerance. (TUNE-0480)

## [2.51.1] — 2026-07-09

### Fixed

- **Codex skill fanout is atomic.** `install.sh --with-codex` now builds generated `~/.codex/skills` adapters in a staging directory and swaps the completed tree into place, preventing transient `missing SKILL.md` startup warnings when Codex launches while the installer is regenerating wrappers.
- **Codex skill wrapper source paths point at nested SKILL.md files.** Generated adapters for `skills/<name>/SKILL.md` now reference `code/datarim/skills/<name>/SKILL.md` instead of the invalid `code/datarim/skills/SKILL.md`, making diagnostics and manual source lookup accurate.

## [2.51.0] — 2026-07-08

### Fixed

- **Coworker model routing is split by task semantics.** Runtime delegation now uses `doc-read` and `classifier` with `deepseek-v4-flash` for literal documentation extraction and short routing only, while meaningful Datarim draft generation uses `datarim-write` with `deepseek-v4-pro`.
- **Adversarial verification no longer routes through Coworker.** `/dr-verify` rejects external coworker providers such as `deepseek`; AC verification, hidden-gap discovery, architecture judgment, root-cause analysis, and other semantic review stay in the selected agent runtime.
- **Legacy Coworker profiles fail closed.** `code`, `codex`, `social`, and legacy `datarim` are documented as disabled Arcanada runtime defaults; source-code reading and voice-bearing content remain native to the selected agent model.
- **Security workflow shellcheck install is resilient to transient runner apt source failures.** The shellcheck jobs now use a preinstalled binary when available and disable broken Microsoft apt source entries before installing Ubuntu's `shellcheck`, preventing external apt repo drift from blocking releases.

## [2.50.2] — 2026-07-06

### Fixed

- **Installer bypasses RTK `find` shims for compound predicates.** `install.sh --with-codex` now resolves a real `find` binary (overrideable with `DATARIM_FIND_BIN`) before cleaning Codex skill wrappers and listing bundled plugins, preventing RTK shim failures when Codex launches the installer with RTK shims already in `PATH`.

## [2.50.1] — 2026-07-06

### Fixed

- **Codex installer self-heals stale temporary probe hooks.** `install.sh --with-codex` now replaces missing `/tmp/*probe*` commands in `~/.codex/hooks.json` with the canonical `~/.local/bin/coworker-hook-guard`, preventing repeated `PreToolUse hook exited with code 127` failures after `/tmp` is cleaned. Valid custom hooks are preserved.

## [2.49.0] — 2026-06-28

### Changed

- **BREAKING (canon): the documentation root is renamed `docs/` → `documentation/`** and split
  into the four Diátaxis categories (`tutorials/`, `how-to/`, `reference/`, `explanation/`),
  with `archive/`, `evolution/`, `release-audit/`, `ephemeral/` as reserved sibling directories
  (a Diátaxis category may NOT take these names). The framework's 19 root docs moved into their
  categories; history is preserved via `git mv`. `documentation/` is now the single canonical
  documentation root ecosystem-wide — the `diataxis-docs` mandate, the `/dr-init` scaffold, the
  Documentation Taxonomy Mandate, and the `/dr-optimize` drift detector all target it.
- **Hard-flip compatibility:** the drift detector now treats a repo still on legacy `docs/` as
  drift. Consumer repos on `docs/` should self-migrate by running
  `/dr-doctor --scope=docs-migration` (idempotent, opt-in, rollback-safe `git mv` + split +
  reference rewrite).

## [2.48.0] — 2026-06-28

**Stop the four shipped framework surfaces from writing the abolished `backlog-archive.md`; add a data-loss-safe terminal-task pruner wired into `/dr-doctor` and `/dr-dream`.** Root-cause fix for completed tasks accumulating in `backlog.md` (68 terminal entries / 107 KB found 2026-06-28). (TUNE-0462)

### Fixed

- **`commands/dr-archive.md` — Step 3 + Cancellation no longer write `backlog-archive.md`.** Step 3b/3c and the Cancellation block told the archiver to write the abolished `backlog-archive.md` (`## Completed` / `## Cancelled`), directly contradicting the same file's Step 7 («abolished v1.19.1») and the canonical SKILL `datarim-system/backlog-and-routing.md`. Because «remove from backlog» was coupled to writing an abolished file, terminal tasks were marked `done` in place and never removed. Both paths now route completion prose to `documentation/archive/{area}/archive-{ID}.md` and cancellation to `documentation/archive/cancelled/archive-{ID}.md`; the `backlog.md` entry is simply removed. (TUNE-0462)
- **`skills/datarim-system/SKILL.md` § Task Disposition Patterns — fourth contradiction removed.** The disposition table still routed `completed`/`cancelled`/`absorbed`/`superseded` prose to the abolished `backlog-archive.md`; all four rows now route to `documentation/archive/{area}/archive-{ID}.md`. (TUNE-0462)

### Added

- **`dev-tools/prune-backlog-terminal.sh`** — a standalone, data-loss-safe pruner that removes terminal-status (`done`/`archived`) entries from `backlog.md`. A terminal entry **with** a corresponding `documentation/archive/{area}/archive-{ID}.md` is pruned; a terminal entry **without** an archive doc is **preserved and surfaced** (never silently dropped — Supreme Directive Law 1). Dry-run by default (`--check`); writes only under `--fix`. Standalone tool, not a branch inside `datarim-doctor.sh` (Validation Discipline). (TUNE-0462)
- **`/dr-doctor` backlog terminal-task cleanup pass** — invokes the pruner in its dry-run/`--fix` model; surfaced archive-less IDs route to a `MAINT-*` follow-up. (TUNE-0462)
- **`/dr-dream` propose-then-apply terminal-task cleanup** — surfaces the terminal-entry count at Step 7 (Lint), proposes the prune at Step 9 (Consolidate), applies only on approval. (TUNE-0462)
- **Tests** — `tests/pre-archive-check.bats` T48/T49 (archive removes the backlog line; never re-creates `backlog-archive.md`) and the new `tests/prune-backlog-terminal.bats` (12 cases covering the prune / preserve-and-surface / leave-pending matrix). (TUNE-0462)

## [2.46.0] — 2026-06-23

**Compliance Step 7 stale-test-count classification rule + deterministic classifier-script template.** Two Class-A evolution follow-ups from consumer review land in one release.

### Added

- **`skills/compliance/SKILL.md` Step 7 — stale test-count classification (non-blocking).** When a commit message claims N/N tests pass but a live re-run reports M/M with M > N, and the additional tests are grep-verifiable in the commit, the discrepancy is classified as informational non-blocking (a normal polish-test addition committed after the run that produced the message) — the live count is recorded as authoritative, not treated as a re-commit trigger or compliance failure. (TUNE-0433)
- **`templates/classifier-script-template.sh`** — a minimal Bash template for a deterministic type-signal classifier: header, `--message-file` parse with an S1 guard, a `msg_matches()` helper, priority-ordered comment > question > task > ambiguous stubs, an exit-code table, and a mandatory-priority note. Generalises the consumer review `classify-message.sh`. (TUNE-0434)

### Note

- v2.45.0 → v2.46.0 also carries the already-merged **verification_mode durability mechanism** (TUNE-0454, commit `35a5f9a`): a per-wish `verification_mode ∈ {one-off, reproducible}` axis orthogonal to `evidence_type`, with a `verification-not-wired` gate (advisory at `/dr-qa`, hard at `/dr-compliance`) requiring a committed `evidence_artifact` for reproducible wishes. Schema is additive/opt-in (v1/v2 unaffected; absent → one-off). See expectations-checklist schema v3.

## [2.45.0] — 2026-06-23

**`/dr-auto` L1 doc-only fast-path + deferral-prose path guard.** Two Class-B follow-ups from consumer review.

### Added

- **`/dr-auto` L1 doc-only fast-path** — for a narrow class (one markdown file, small, no runtime behaviour) the orchestrator now runs a lightweight inline style/banlist + cross-reference check and writes a `qa-stub` artefact instead of silently skipping `/dr-qa`; the compliance Documentation Checklist recognises the stub (no spurious "QA report absent" advisory). (TUNE-0445)

### Fixed

- **`dev-tools/check-deferral-prose.sh` `--file` guard** now accepts paths containing spaces while keeping path-traversal protection (explicit `..` and control-character rejects); bats regression added. (TUNE-0446)

## [2.44.0] — 2026-06-22

**`/dr-save` resume block — `/dr-continue {SESSION-ID}` copy-paste command + task-name label.** The resume block prints `/dr-continue {SESSION-ID}` as the deterministic single-session selector (defeats latest-by-mtime foreign-session resume in a shared workspace), annotated with a sanitised task-name from the active-task index and a saved-time derived from the session id. Multi-task saves list only the other active ids; single-task suppresses the line. Producer-only — `/dr-continue` already accepts `{SESSION-ID}`, no schema change. New byte-identity mirror gate `dev-tools/check-resume-block-mirror.sh` locks the two resume-block fences. (TUNE-0441)

## [2.43.0] — 2026-06-20

**Spec-traceability embedded in the pipeline.** The spec-graph is now woven through the pipeline stages so PRD → plan → implementation traceability is carried structurally rather than reconstructed after the fact. (TUNE-0435)

## [2.42.0] — 2026-06-19

**Spec-traceability R8 — CI + pre-commit enforcement, `/dr-spec` command, 4-surface sync.** Adds CI and pre-commit enforcement of spec-traceability, documents the `/dr-spec` command, and synchronises the contract across its four surfaces. (TUNE-0432)

## [2.41.0] — 2026-06-18

**POSIX re-exec preamble + multi-distro Docker install-matrix harness.** install.sh now includes a POSIX-safe re-exec preamble (before `set -euo pipefail`) that transparently re-execs under bash when invoked via `sh`; prints an actionable error and exits 2 when bash is absent. Verified across 7 Docker images (rockylinux:9, almalinux:9, fedora:latest, redhat/ubi9-minimal, debian:stable-slim, ubuntu:latest, alpine:latest) via the new `dev-tools/install-matrix.sh` harness — claude, codex and cursor vendors all install (vendor-aware post-install assertions). RedHat family installs — previously broken when invoked via `sh` — now pass. Codex install on Windows (Git Bash) is fixed: an unmaterialised `AGENTS.md` symlink now falls back to copying `CLAUDE.md`. Added TDD preflight bats and per-vendor post-install container assertions. Docs updated: bash + git prerequisites and "run via bash, not sh" in README and getting-started.md; OS matrix in use-cases.md.

## [2.39.0] — 2026-06-16

Pre-archive unpushed-commits gate. `/dr-archive` now stops when a touched repository has committed-but-unpushed commits and the task type is `bugfix`/`feature`/`refactor`, closing the archived-but-unmerged gap (Step 0.1 covered only the dirty working tree).

### Added

- **`/dr-archive` Step 0.12 — Pre-Archive Unpushed-Commits Gate** — a sibling sub-step of Step 0.1 (not a rewrite). Per touched repo it runs the new detector and, on committed-but-unpushed commits for an in-scope task type, halts with a three-way prompt: Push / Verify cherry-picked or merged elsewhere / Accept loss (recorded in the archive doc Known Outstanding State section, never a silent continue).
- **`dev-tools/check-unpushed-commits.sh`** — detection helper emitting `stop` / `advisory` / `clean`. Comparison base resolves `@{u}` then `origin/<default-branch>` via `git symbolic-ref` then last-resort `origin/main`; fail-open on an unresolvable base (detached HEAD, no origin, shallow clone) so it never false-STOPs an archive.
- **`tests/check-unpushed-commits.bats`** — 20 contract cases (trigger set, base-resolution chain, fail-open edge cases, spec-lint of the Step 0.12 prose).

## [2.37.0] — 2026-06-14

Artifact Language Policy. The free-generated body of runtime artefacts (creative / PRD / plan / the analytical body of archive / reflection / compliance-report) now defaults to English, with an operator-configurable per-project override. (Version 2.35.0 was a parallel-session duplicate of this entry and is intentionally skipped — see the version note under 2.36.0.)

### Added

- **`CLAUDE.md` § Artifact Language Policy** — declares the English default for the free-generated body of runtime artefacts, adjacent to the English-Only shipped-surface section. The directive is auto-loaded into context at generation time; the coworker delegation path mirrors it via a new §12 in `skills/coworker-context/SKILL.md`.
- **Operator-configurable language override, no code** — the default is overridable per project with a single documented line in the consumer's own `CLAUDE.md` § Project-Specific Configuration (`Artifact language: <lang>`); a secondary `DATARIM_ARTIFACT_LANG` convention is documented for shell-aware coworker call sites. No new validator, no config file, no change to the closed init-task schema.

### Fixed

- **network-exposure gate no longer false-blocks init-task-only tasks** — at early pipeline stages a task may have only an init-task artefact (no priority/type by schema); the tiered gate now resolves to `skip` (or `advisory_warn` when a network-diff signal is present) instead of fail-closing to `hard_block`. Fail-closed is preserved for genuinely malformed task descriptions. Three new regression tests pin the contract.

### Excluded

- The English default never touches verbatim operator input (init-task brief and append-log), the intentionally operator-facing canonical sections, or ordinary user-project content — content-work skills and commands stay exempt.

## [2.36.0] — 2026-06-14

`/dr-auto` surfaces the compliance outcome before the CTA.

### Changed

- **`commands/dr-auto.md`** terminal-cleanup step now prints one line stating how `/dr-compliance` resolved — the verdict (`COMPLIANT` / `COMPLIANT_WITH_NOTES`) when a compliance stage ran, or a skip-by-design reason at complexity levels whose routing has no compliance stage — immediately before the call-to-action block. Previously the operator saw only a bare archive CTA, which read as "compliance is never proposed".

> Version note: 2.35.0 was assigned in a parallel session to an earlier draft of the Artifact Language Policy and superseded by 2.37.0; the number is intentionally not reused.

## [2.34.0] — 2026-06-14

Self-enforcing `/dr-auto` dispatch contract + navigation-map drift fixes.

### Added

- **Self-enforcing `/dr-auto` dispatch contract** — the `commands/dr-auto.md` Step 5 re-assert sub-bullet is promoted from advisory prose to a mandatory pre-dispatch MUST-gate. Before spawning any stage subagent the orchestrator MUST run `auto-mode-marker.sh reassert` as the first action of every per-stage dispatch.
- **Regression lint `check-dr-auto-reassert-wiring.sh`** — a deterministic shell lint scans `commands/dr-auto.md` Step 5 and exits 1 whenever the executable `auto-mode-marker.sh reassert` invocation regresses to prose-only. Registered in CI (`.github/workflows/dev-tools-lint.yml`). Fence-exclusion logic ensures illustrative fenced blocks do not false-pass.
- **`tests/check-dr-auto-reassert-wiring.bats`** — 3 tests pinning the lint contract: passes on the wired spec, fails on a prose-only synthetic fixture, exits 2 on a usage error.

### Changed

- **Visual-map drift fixes** — `command-dependencies.md` is registered in the routing-invariants drift-mapping, and a `/dr-compliance` row is added to the panels-and-quality Quality Rules table.

## [2.33.0] — 2026-06-14

Autonomous-mode marker resilience. The `/dr-auto` orchestration marker `.auto-mode-active` could vanish mid-cycle during subagent dispatch (a spawned subagent then ran in fail-safe non-auto, correctly but unexpectedly), and the `DATARIM_AUTO_MODE` env-var is not inherited by Agent-tool subagents — so even an intact marker file did not activate the mode for a spawned subagent. This release closes both root causes (Class B — auto-mode activation contract change).

### Added

- **`dev-tools/auto-mode-marker.sh`** — pure-shell helper with two verbs: `reassert` (idempotently restores a vanished or stale marker before a dispatch; a true no-op on a valid marker, so TTL-staleness checks are not perturbed) and `subagent-active` (decides whether a spawned subagent should run autonomously from a valid marker file + task-id match + an explicit prompt auto-signal, without requiring the inherited env-var). The marker path is centralised in a single `MARKER_RELPATH` constant for forward-compatibility with per-task namespacing.
- **`tests/dr-auto-marker-resilience.bats`** — six regression tests: re-assert restores a vanished marker; re-assert is idempotent; a subagent activates without the env-var; fail-safe is preserved on a true mismatch (no marker and no signal); non-auto on a different task-id; non-auto with a valid marker but no auto-signal.

### Changed

- **`skills/autonomous-mode/SKILL.md`** § "When this skill is active" — adds a "Spawned subagents (relaxed activation)" sub-rule: a spawned subagent whose prompt carries an explicit auto-signal activates from a valid marker file + task-id match alone, no inherited env-var required. The top-level cycle still requires all three conditions.
- **`commands/dr-auto.md`** Step 5 — the dispatcher re-asserts the marker before each subagent dispatch and carries the auto-signal into the subagent prompt.

## [2.32.0] — 2026-06-14

Public-surface de-personalisation (Class A — shipped-surface privacy gate).

### Security

- **Public-surface de-personalisation** — personal names, handles, ecosystem hostnames, numeric GIDs, and Vault paths are removed from all shipped framework artefacts. A new CI gate `scripts/personal-id-gate.sh` scans the shipped surface against `dev-tools/personal-id-forbidden.regex` on every PR, blocking any artefact that carries operator-private data. Operator-specific configuration now lives exclusively in the gitignored `${DATARIM_LOCAL}/config/personal.env`, loaded by a new generic `cli/lib/load-local-config.sh` (fail-soft, key-validated, no `eval`/`source`).
- **Security Mandate extended with S3.1** — a new sub-rule in `CLAUDE.md` § Security Mandate and `skills/security-baseline/SKILL.md` § S3.1 codifies the no-personal-data policy for shipped artefacts, references the gate and loader, and defines the inline exemption fence (`<!-- gate:example-only -->`).

### Added

- **Personal config overlay (`~/.claude/local/config/`)** — `install.sh` now creates a `config/` sub-directory inside the local overlay with a self-documenting `README.md` template. The generic loader reads `personal.env` from that path and exports valid keys into the shell environment — without executing any value. Four bats tests cover the injection-safety, bad-key, valid-key, and missing-file contracts.
- **Command-dependency graph** — a machine-readable YAML source of truth (`dev-tools/command-graph.yaml`, 24 commands) records every command's stage, prerequisites, successors, and optional-at complexity levels. A derived Mermaid diagram (`skills/visual-maps/command-dependencies.md`) provides the human-readable view. Four bats tests validate YAML integrity, minimum command count, core-command presence, and diagram content.

### Changed

- **OG-1 resolved: `/dr-help` added to orchestrator rules** — the single outlier in `plugins/dr-orchestrate/rules/default.yaml` is closed; `/dr-help` is now a resolvable pattern (confidence 0.95), aligning the classifier with the soak corpus, three existing surfaces, and the contract test. All 8 rules-loader tests pass.

## [2.31.0] — 2026-06-10

An anti-deferral gate. The framework let an agent label its own unfinished work "out of scope / informational / not a blocker / I'll fix later" and still pass QA, compliance, and archive — discipline-reliance that demonstrably failed (an agent left a stale counter in a runbook paragraph it had just rewritten, called it informational, and moved to archive). The fix is deterministic: prose is not trusted; the touched-file set is the ownership boundary; a deferral is only legitimate when time-dependent or hard-external-blocked AND backed by a verifiable follow-up / `blocked_by` artefact.

### Added

- **`dev-tools/check-deferral-prose.sh`** — scans a QA / compliance report for deferral-tell phrases (a documented, extensible floor) and cross-checks each hit against the touched-file set derived from `git merge-base HEAD origin/main..HEAD`. A deferral phrase co-located with a file the agent touched, lacking a verifiable follow-up / `blocked_by` artefact, exits 1 (BLOCKED). Foreign-scope phrases and artefact-backed deferrals pass. Fail-open-with-warning when the touched set cannot be computed — an infra hiccup never false-blocks. Modelled on `check-banlist-on-prose.sh`; pure shell; exit 0/1/2.
- **Override authorship** in `dev-tools/check-expectations-checklist.sh` — new `override_by` / `override_class` / `override_artifact` fields. `verify_routing` now rejects an agent-authored prose-only override on a `partial`/`missed` wish (the self-certification loophole): an agent override requires an allowed class (`time-dependent` / `external-blocker` / `operator-authorized` / `plan-scope-boundary`) plus an artefact ID that exists in `backlog.md` / `tasks.md`. Operator-authored overrides are accepted unconditionally. Absent `override_by` defaults to `agent` (back-compat, most restrictive). New columns are appended to the emit row — old readers are unaffected.
- **`/dr-archive` Step 0.45** — mandatory "Expectations re-validation + anti-deferral gate", inserted between the network gate (0.3) and reflection (0.5). Placed before reflection on purpose: reflection's follow-up heuristic must not launder a self-inflicted loose end into a backlog item ahead of the gate.
- **Operating rule FB-5a** — canonical text in the consumer mandate (`documentation/mandates/autonomous-agents.md`), machine-readable mirror in `plugins/dr-orchestrate/rules/fb-rules.yaml`: complete reversible authorized work yourself (e.g. an authorized `git push`), do not hand it back; defer only when time-dependent or hard-external-blocked, and only with a traceable artefact.
- **Quoted-phrase exclusion + dual-repo scope** in `dev-tools/check-deferral-prose.sh`. The scanner now ignores deferral-tell phrases inside fenced code blocks or Markdown blockquotes — a report *about* the gate inevitably quotes the tell-phrases next to the gate's own filenames, and the hard compliance gate must not false-block on a quotation; live prose on its own line still scans. New repeatable `--extra-repo <path>` flag adds a nested repository's `merge-base..HEAD` touched-set (additive, fail-open preserved) so the gate is no longer a no-op for dual-repo framework tasks whose reports and code live in different repos; `/dr-compliance` Step 5c and `/dr-archive` Step 0.45 instruct passing it.
- **Regression suites** `tests/check-deferral-prose.bats` (14), `tests/check-expectations-override-authorship.bats` (6), `tests/dr-archive-step04-anti-deferral.bats` (3), `tests/dr-compliance-deferral-gate.bats` (3).

### Changed

- **`/dr-qa` Layer 3b** runs the deferral scan as an advisory (PASS_WITH_NOTES, warns that compliance will hard-block). **`/dr-compliance` Step 5c** runs it as a hard gate → NON-COMPLIANT on a finding. Mirrors the existing evidence-type advisory-at-QA / hard-at-compliance escalation.
- **`skills/expectations-checklist/SKILL.md`** documents the new override fields and the updated CONDITIONAL_PASS / BLOCKED semantics.

## [2.30.0] — 2026-06-06

Prod-readiness gate for deploy-class tasks + anti-self-suppression in self-evolution.

### Added

- **Prod-readiness gate for deploy-class tasks** — a two-stage blocking gate verifies that the production runner is symmetric to the test runner before the pipeline recommends a merge, and again before a task can be archived. `/dr-qa` gains Layer 4g (a read-only test↔prod probe of sudoers, PATH, ports, systemd units, and runtime versions) and `/dr-archive` gains Step 0.4 (archive is blocked until the production merge is done *and* verified). The gate arms only for deploy-class work — tasks touching systemd units, sudoers, CI cutover jobs, or `.env-deploy` templates — detected by a new classifier `dev-tools/check-deploy-class.sh`. Production stays hard-gated: the probe is strictly read-only and predicts impact; any mutation is an explicit operator action.
- **New skill: prod-readiness-probe** — defines what the gate checks and how it reports, with a four-verdict vocabulary (`SKIP` / `PASS` / `FAIL` / `BLOCKED`; `BLOCKED` never auto-resolves to `PASS` on an unreachable host). Hybrid execution: a project may author an optional `datarim/deploy-readiness.yml` contract (validated by `dev-tools/check-deploy-readiness.sh`) for a deterministic probe, or the probe falls back to an agent-driven checklist. The framework core stays stack-agnostic.

### Changed

- **Self-evolution gains an anti-self-suppression rule** — a reflection lesson that recurs (matching a prior reflection or describing a repeat of a known failure) can no longer be declined as "redundant with existing contract" and demoted to a memory note. A new evolution category `promote-recurring-incident-to-gate` turns such a recurring advisory lesson into an enforced gate. The rule fires only on demonstrated recurrence, with cited evidence; genuinely novel lessons may still be declined.

## [2.29.0] — 2026-06-06

Command-surface hygiene plus two workflow reworks. A new `/dr-quick` fast-lane handles trivial fixes without the full pipeline; `/dr-auto` becomes a subagent orchestrator; and reflection moves from archive to the compliance gate with a freshness marker.

### Added

- **`/dr-quick` fast-lane** — a lightweight command for trivial fixes or quick lookups that skips the heavy `init → prd → plan` pipeline. It assigns a `QCK-XXXX` task id (new universal area-prefix, archived under `quick/`), runs a fast context scan on the runtime's cheapest reasoning tier to locate where the change belongs, applies the fix, and writes a short archive entry — no PRD, plan, QA, or compliance. For one-file edits where waiting for full analysis is pure overhead.
- **`dev-tools/reflection-freshness.sh`** — a four-branch freshness helper (absent file / absent marker / stale marker / fresh) backing the reflection-reuse gate, with an 11-case bats regression suite.

### Changed

- **Reflection moves to `/dr-compliance`.** Reflection (lessons-learned + evolution proposals) now runs at a passing `/dr-compliance` verdict and stamps the reflection with a `reflection_basis` marker derived from the compliance report. `/dr-archive` Step 0.5 becomes a freshness gate: it re-runs reflection only when the file is absent, the marker is absent, or the marker is stale versus the current compliance report — otherwise it reuses the existing reflection. The mandatory-reflection guarantee is preserved: a task archived without a prior compliance pass still force-generates. The `reflection_basis` is stamped last, after the compliance report's human-summary append, so the hash matches the final report.
- **`/dr-auto` is now a subagent orchestrator.** Instead of chaining slash commands, `/dr-auto` spawns the matching agent per stage (planner / architect / developer / reviewer / compliance), summarises each result, and routes to the next stage. It drives a task to a passing `/dr-compliance` + reflection and stops there — archival stays an explicit operator step. Re-entering an already-completed stage after a review finding is first-class (the artefact is updated, not recreated).

### Removed

- **Deprecated command aliases.** The `/dr-continue` alias and the `dr-continue-snapshot-replay` skill alias were removed — one canonical name per concept (`/dr-next` and `dr-next-snapshot-replay`). Live inventory is now 24 commands and 54 skills.

## [2.28.0] — 2026-06-01

Tag-driven release environment provisioning, closing a first-publish gap in the autonomous release rails shipped in 2.27.0.

### Added

- **`dev-tools/provision-release-env.sh`** sets up a GitHub deployment environment for a tag-driven publish (`on: push: tags: [v*]`). GitHub creates environments with a default policy that matches protected *branches* and silently excludes *tags*, so the first tag-driven publish of a brand-new package is rejected. The provisioner sets `custom_branch_policies=true` plus a `{name: v*, type: tag}` deployment-branch-policy, and preserves required reviewers on the manual-approval environment. Dry-run by default (only prints planned GitHub API calls unless `--apply`), idempotent (re-running skips a tag policy already present), with the GitHub API edge injected for deterministic testing (13 new regression cases).

### Changed

- **Release docs.** A new how-to walks through provisioning (script quick-path, reviewer-id resolution, manual API equivalent, verification commands). The PyPI first-publish how-to and the release-process playbook now cross-reference it as a one-time prerequisite before the first publish.

## [2.27.0] — 2026-05-31

Autonomous release policy with fail-closed safety rails (Class B). The agent may now publish `patch`/`minor` versions of Arcanada-owned packages to public registries (PyPI / GitHub Releases / npm) end-to-end without an operator prompt, while `major` and any `0.x` breaking change always escalate. Publication is irreversible (PyPI yank ≠ delete; Rekor entries are permanent), so autonomy ships with designed rails, not a one-line mandate edit.

### Added

- `dev-tools/release-classify.sh` — deterministic SemVer bump classifier (Conventional Commits + optional structural API-diff override). `--stamp` mode emits the verdict into an annotated tag; `--test` self-runs fixtures. The API-diff override is fail-closed on tool-absence (`api_diff=unavailable` never downgrades a bump).
- `dev-tools/release-gate.sh` — fail-closed pre-publish gate chain (CI green / `/dr-qa` ALL_PASS / signed pipeline present / branch == main / version not already published / classifier `escalate=false`). Any red aborts before the tag; `major`/`0.x`-breaking exits 10 (escalate); a post-publish install-smoke failure exits non-zero after the tag for rollback. Writes a per-release audit record to `docs/release-audit/`.
- `.github/workflows/release.yml` — a `classify` predecessor job reads the agent-stamped bump level, re-classifies in CI (`max(stamped, ci)`), and the `release` job selects a conditional `environment` (`release-auto` for patch/minor, `release-manual` requiring an operator reviewer for major).
- `docs/how-to/{pypi-first-publish,release-rollback,version-0x-policy}.md` — operator playbooks.

### Changed

- Autonomous-agents mandate gains a narrowly-scoped carve-out for autonomous patch/minor public-package release; every other hard-gated action is unchanged. Machine-readable mirror in `plugins/dr-orchestrate/rules/fb-rules.yaml` (`hard_gate_carve_outs`).

## [2.26.0] — 2026-05-29

A KB-integrity protection bundle. One architectural defect produced three symptoms — a lost `backlog.md` (overwritten via an `awk … > file` redirect with no pre-write backup), a nested `datarim/datarim/`, and append-only ledgers landing in a legacy `datarim/docs/`. Root cause: no shared path resolver, and `--root` meant the `datarim/` dir in the doctor but the repo-root everywhere else.

### Added

- **Canonical KB-root resolver** `scripts/lib/resolve-datarim-root.sh`. `resolve_datarim_root [start]` echoes the **repo-root** (the parent of the KB-marked `datarim/`) using the documented git-toplevel-anchor + walk-up rule; `assert_not_nested_datarim <root>` rejects a root already inside a `datarim/` (the `datarim/datarim/` vector). Replaces three divergent walk-up re-implementations with one source of truth. `--root` now means repo-root everywhere.
- **Pre-overwrite backup primitive** `scripts/lib/kb-backup.sh`. `backup_critical_kb_file <repo-root> <relpath>` copies a critical KB file to `datarim/.backups/<basename>.<ISO-ts>.bak` before it is overwritten, with FIFO rotation (`DR_KB_BACKUP_KEEP`, default 10), `chmod 700` dir / `chmod 600` files, and strict fail-soft semantics (a failed backup never blocks the write). Reuses the portable `acquire_plugin_lock`. Critical allowlist: `backlog.md backlog-archive.md tasks.md activeContext.md progress.md`.
- **Hook-level enforcement.** `coworker-hook-guard.sh` PreToolUse `Write` and `Bash` branches take a fail-soft pre-overwrite backup when the target is a critical KB file — catching both the Write tool and `awk`/`tee`/`>`/`>>` redirect overwrites, on every machine, since neither calls a framework shell library. `datarim/.backups/` is gitignored by the wholesale `datarim/` ignore and added to the `file-sync-config` Syncthing/iCloud/rclone ignore set (host-local recovery ground-truth, never replicated).
- **Recovery how-to** `docs/how-to/recover-datarim-files.md` — per-file source-of-truth priority table (backup → sync-conflict → task artefacts → archive frontmatter → transcripts), restore recipes, and the `datarim-doctor --fix` repair recipe.
- **`datarim-doctor.sh` migration pass** (`--scope=history`, also runs under `--scope=all`/`--fix`): moves the ledgers to `datarim/history/`, relocates any architecture ADR to `documentation/architecture/` (task-id prefix stripped → `ADR-0002-`), rewrites the consumer `.gitignore` to the glob+negation form, and removes the empty `docs/` — idempotently and losslessly. Auto-heals on `/dr-init` Step 2.4. Reuses the existing lock + pre-write backup tarball; leaves the `EMITTED_COUNT` invariant untouched (orthogonal to the ledger move).
- **Regression suites** `tests/resolve-datarim-root.bats` (11), `tests/kb-backup.bats` (13), `tests/datarim-datarim-nesting-regression.bats` (4), `tests/doctor-root-contract.bats` (8), `tests/coworker-guard-kb-backup.bats` (9), plus `tests/datarim-doctor-history-migration.bats` (13) and `tests/datarim-history-gitignore-negation.bats` (5).

### Changed

- **`--root` is repo-root canonical.** `datarim-doctor.sh` now treats `--root` as the repo-root (deriving `<repo-root>/datarim` internally), matching how `/dr-init` Step 2.4 and `/dr-doctor` already invoke it — this is why the `docs→history` migration silently never fired through the pipeline before. A one-release transition shim normalises a legacy `datarim/`-dir argument and warns. The snapshot writer and the `dev-tools/check-*.sh` validators source the resolver so a nested cwd still finds the repo-root.
- **Consumer knowledge bases retire the misleadingly-named `datarim/docs/` ledger directory.** Append-only ledgers (`evolution-log.md`, `activity-log.md`, `patterns.md`) now live in `datarim/history/`, committed to git via a `.gitignore` negation block (`/datarim/*` + `!/datarim/history/` + `!/datarim/history/**`). The generic «docs» name — copied from the framework source-tree — had caused a near-miss deletion when a cleanup agent mistook the live ledgers for duplicate documentation.
- **All framework write-instructions** (`/dr-archive`, `/dr-optimize`, `/dr-dream`, reflecting/evolution/dream skills, optimizer/librarian agents, `/dr-do` patterns reference) now target `datarim/history/`.
- **Storage-contract docs** (`skills/datarim-system/path-and-storage.md`, `CLAUDE.md` state tree, `docs/getting-started.md`) describe `history/`, the gitignore-negation gotcha, and point at the resolver as the canonical implementation of the path rule.

### Note

- The framework source-tree `code/datarim/docs/` (real user documentation + product evolution ledger) is unchanged — only consumer knowledge bases migrate. Bash-redirect backup detection is best-effort (literal `>`/`>>`/`tee` targets); obfuscated/computed redirects are documented as out of scope in the recovery how-to.

## [2.24.0] — 2026-05-28

### Changed

- **coworker-hook-guard Read gate: line-count → estimated-token model.** The `Read`/`view` gate no longer counts lines (`wc -l`, blind to per-line density — a 1-line minified/base64 file read as "1 line"). It now estimates tokens as `wc -c / divisor` (divisor by extension, conservative-downward: `.b64`/`.base64` → 1, `.min.js`/`.min.css` → 2, otherwise → 3) — pure bash, ~1 ms, zero model, zero network. Two env-tunable thresholds: delegation `COWORKER_GUARD_DELEGATE_TOKENS` (default 10000) and a hard ceiling `COWORKER_GUARD_CEILING_TOKENS` (default 100000) that routes to grep-only and never to any LLM. Opt-in fail-soft tokenizer behind `COWORKER_GUARD_USE_TOKENIZER=1` (`COWORKER_GUARD_TOKENIZER_BIN`); absent/erroring binary silently falls back to the heuristic.
- **Legacy line-count vars deprecated, never reinterpreted.** `COWORKER_GUARD_READ_THRESHOLD` / `KIMI_GUARD_READ_THRESHOLD` are ignored under the token model; if set, the guard emits a single SessionStart deprecation note naming the new vars (it does NOT silently reinterpret a stale `=700` as 700 bytes).
- **Two deny messages bound to the crossed threshold, guarded by a defensive invariant.** The delegation deny leads with the Bash-native edit hatch (`python3`/`sed` are not gated, so the `Edit` Read-precondition is moot), then `coworker ask`, then a relaunch-only env-override note (an in-session `! export` never reaches the hook). The ceiling deny steers to `sed`/`grep -n`/`head` windows and MUST NOT suggest `coworker ask`. A § Defensive Invariants precondition guard exits 2 if a future refactor decouples the wording from the crossed tier.
- **Delegation mandate harmonized to the token unit across all surfaces.** The written ">600 lines summed" trigger became ">15000 estimated tokens summed" across the canonical fragment, the Cursor `.mdc`, the regenerated Codex `AGENTS.override.md`, the Cursor rule, and `~/.claude/CLAUDE.md`. The git-diff/log trigger stays line-based (diffs are uniform prose).
- **RTK upgraded 0.40.0 → 0.42.0** and the signal/bulk passthrough re-validated (passthrough/plugin + live pytest green; `git push` passes through with its completion marker intact while bulk reads are still RTK-reduced). Upstream `rtk-ai/rtk#2121` ("built-in signal/bulk classifier") remains OPEN, so the local `rtk-signal-guard.sh` passthrough store is retained, not simplified.

### Fixed

- **`git show <ref>:<path>` blob-read false-positive in the Bash branch.** The guard conflated `git show <commit>` (diff/log dump, delegation-worthy) with `git show <ref>:<path>` (blob read — small, signal not bulk). A colon-shape probe now passes the blob form through, and the reset-case was extended to cover `| sed`, `| awk`, `--no-pager`, and a stdout redirect (`X > file` yields no stdout to pipe into `coworker ask`).

### Added

- **Guard regression suites.** `tests/test-coworker-hook-guard-token-threshold.bats` (delegate/ceiling bands, divisor classes, legacy-var ignore, opt-in tokenizer fail-soft, deny-wording invariant) and `tests/test-coworker-hook-guard-git-show.bats` (blob passthrough vs diff delegation, extended reset-case). The Codex parity suite's Read fixture was re-based on byte size rather than line count.

- **`documentation/infrastructure/Coworker.md` § Hook enforcement — escape-hatch.** Documents the catch-22 Read→Edit unblock (Bash `python3`/`sed`/`grep -n` are not gated), that the deny "approve" is dead in accept-edits / autonomous mode, the in-session `! export` footgun, and the ceiling → grep-only path.

## [2.23.0] — 2026-05-28

### Added

- **Canonical Runtime Support Matrix in `docs/use-cases.md`.** New § Runtime support documents the three supported runtimes (Claude Code primary, Codex CLI parity via `coworker rtk` shim, Cursor parity via its native `beforeShellExecution` hook) with a 5-column matrix (Runtime / Install command / Hook integration / Bulk-read economy via RTK / Status). Cursor RTK parity is delivered by `coworker rtk enable` (Coworker v0.6.2+), which registers `rtk hook cursor` in `~/.cursor/hooks.json`; the prior «no native hook / inherited» framing was inaccurate. All shipped surfaces (`README.md`, `docs/getting-started.md`, `CLAUDE.md`, `templates/coworker-delegation-fragment.md`) link back to this matrix as the single source of truth — zero claim drift across surfaces.
- **RTK realities documented in `templates/coworker-delegation-fragment.md`.** New paragraph in § RTK plugin (opt-in) cites the measured impact of out-of-box `rtk` on macOS (`git status` +108%, `git log --oneline -50` +6924%, lost `git push` completion marker on some repos — upstream issue rtk-ai/rtk#2121) and contrasts it with the `coworker rtk` plugin, which guards signal-bearing git/gh commands via a 13-pattern passthrough allowlist while still applying bulk-read economy to log dumps, file content reads, and `git diff`. Multi-runtime parity preserved via the bundled Codex CLI shim.

### Changed

- **VERSION 2.22.0 → 2.23.0** (minor — documentation refresh + multi-agent narrative correction; no breaking runtime change).
- **CLAUDE.md skill count** corrected from «45 skills, 10 with supporting fragment directories» to live inventory «55 skills, 11 with supporting fragment directories» (drift accumulated across TUNE-0304 universal-layout migration + downstream skill additions through v2.22.0).
- **CLAUDE.md command count** corrected from «23 commands core + 1 plugin» to «24 commands core + 1 plugin».
- **README.md badge + Features section counts** synced to live inventory (18 agents, 55 skills, 24 commands).
- **`docs/getting-started.md` § Choose your runtime** rewritten to enumerate Claude Code / Codex CLI / Cursor with the honest Cursor disclaimer and a link to the canonical matrix in `use-cases.md`.

## [2.22.0] — 2026-05-26

### Added

- **TUNE-0308 epic completion.** Outsider-friendly English instruction surface refresh across 164 shipped files; `dev-tools/check-jargon-gloss.sh` validator + jargon manifest enforcing first-use glosses for in-house terms.
- **TUNE-0319 init-task Q&A round-trip extension.** `dev-tools/append-init-task-qa.sh` extended with `--decided-by agent` rationale-length gate (≥50 non-whitespace chars), `--conflict-with <wish_id>` flag, and `/dr-qa` Layer 3b retroactive backfill detector. Skill `skills/init-task-persistence/SKILL.md` § Q&A round-trip contract; bats coverage in `tests/append-init-task-qa.bats`.
- **`/dr-archive` body-english fail-hard flip.** `dev-tools/check-body-english.sh` flips from advisory warning to fail-hard block at archive time on any shipped artefact carrying non-allowlisted non-ASCII without the `<!-- allow-non-ascii: <reason> -->` marker.
- **English-Only mandate in 4 CLAUDE.md.** `~/.claude/CLAUDE.md`, `<workspace>/CLAUDE.md`, `Projects/Datarim/CLAUDE.md`, `code/datarim/CLAUDE.md` carry the same English-Only Shipped Instruction Surface rule with shared allowlist and validator-marker contract.
- **V-AC axis-split Pattern 2.** `skills/v-ac-axis-split/SKILL.md` gains Pattern 2 — gate-activation axis dry-run during `/dr-plan` Component Breakdown.

### Changed

- **VERSION 2.21.0 → 2.22.0** (TUNE-0308 epic completion + TUNE-0319 follow-up).
- Surfaces synced: `code/datarim/VERSION`, `code/datarim/CLAUDE.md` (Version line), `code/datarim/README.md` (badge ×2), `Projects/Datarim/CLAUDE.md` (Текущая версия), `Projects/Datarim/README.md` (Версия), `Projects/Websites/datarim.club/config.php` (version key), `Projects/Websites/datarim.club/pages/changelog.php` (new release entry).

## [2.21.0] — 2026-05-25

### Added

- **Universal directory-per-skill layout (TUNE-0304).** Все 55 skills переведены из flat `skills/<name>.md` в canonical agentskills.io v1.0.0 формат `skills/<name>/SKILL.md`. Layout совместим с Claude Code, Codex CLI и Cursor IDE. 11 split-architecture skills (datarim-system, evolution, ai-quality, testing, utilities, visual-maps, и др.) теперь имеют router `SKILL.md` рядом с fragment'ами в одной директории. 55 устаревших flat-источников удалены (Phase 5 contract removal).
- **Runtime-agnostic frontmatter (TUNE-0304).** Поле `runtime:` (52 файла) удалено целиком — datarim-private convention, никем не читалось. Hardcode `model: sonnet|opus|haiku` (15 skills + 18 agents) заменён на `model: inherit` как default + опциональный `metadata.model_tier: reasoning|balanced|fast|cheap` для аудита. Маппинг tier→model вынесен в новый `config/model-tiers.yaml` (current Claude 4.x + OpenAI/Google equivalents).
- **`install.sh --with-cursor` (TUNE-0304).** Новый target: mirror каждого `skills/<name>/SKILL.md` → `$CURSOR_DIR/skills/<name>.md` (flat copy, не symlink — Windows + FAT + R7 deferred-validation posture). `CURSOR_DIR` env var (default `$HOME/.cursor`). Композиция с `--with-claude` / `--with-codex`. Bats T47-T50 + T48b (.system exclusion). **[deferred-validation]** — live smoke в Cursor IDE откладывается до получения operator licence; R7 accepted-risk в PRD.
- **Sibling-reference contract (TUNE-0304).** Внутри SKILL.md ссылки на co-located bundle-файлы переписаны на sibling-relative форму (`pipeline-routing.md` вместо `skills/visual-maps/pipeline-routing.md`). 38 refs across 6 split-arch skills (ai-quality, datarim-system, evolution, testing, utilities, visual-maps). Per agentskills.io v1.0.0 SKILL.md + ассеты считаются единым bundle'ом, переносимым как блок. Новый `dev-tools/check-skill-sibling-refs.sh` enforce'ит invariant (6/6 bats green).
- **Dev-tools для миграции (TUNE-0304).** Пять новых script + 48 bats: `check-skill-layout.sh` (V-AC-1 strict + `--allow-flat-coexistence` hybrid mode), `check-skill-frontmatter.sh` (rewritten under new schema), `migrate-skill.sh` (per-skill flat→nested migrator, idempotent), `rewrite-skill-refs.sh` (repo-wide `skills/<name>.md` → `skills/<name>/SKILL.md` rewriter for `.md/.sh/.yaml/.yml`), `check-skill-sibling-refs.sh` (sibling-ref invariant).
- **Migration runbook (TUNE-0304).** `docs/how-to/migrate-to-skill-md-layout.md` — operator runbook (Steps 1–5 + rollback + frontmatter normalisation contract).
- **Evolution log entry (TUNE-0304).** `docs/evolution/2026-Q2-TUNE-0304-universal-skills.md` — rationale, migration matrix, deferred items.

### Changed

- **VERSION 2.20.0 → 2.21.0** (minor — schema migration, no breaking runtime change для consumer'ов на symlink-default operating model; copy-mode users — прогнать `git pull && ./install.sh --copy --force --yes` для resync).
- **`dev-tools/hooks/dr-output-stop.py`** — 4 residual reference на legacy `skills/cta-format.md` / `skills/human-summary.md` обновлены до canonical `skills/cta-format/SKILL.md` / `skills/human-summary/SKILL.md`.
- **`config/model-tiers.yaml` location.** Per Constraint C3 — Codex `.system/` namespace зарезервирован под bundled skills (imagegen, openai-docs, plugin-creator, skill-creator, skill-installer); Datarim runtime configuration живёт в `config/model-tiers.yaml` at repo root. PRD V-AC-5 draft path переопределён task-description C3 (init-task Q&A round 1).

### Deferred

- **Codex 55→1 dir-symlink collapse** — direct conflict между PRD V-AC-7 (`~/.agents/skills/<name>`) и plan §6.5 (`~/.codex/skills/datarim`) + Constraint C5 «existing paths must remain resolvable during transition». Operator-decision L5 architectural pick откладывается; existing TUNE-0297 `fanout_codex_ux` wrappers продолжают работать (Codex live smoke 2026-05-25 confirms discovery через `~/.codex/skills/`).

### Operator action required

- **Symlink-default users**: после `git pull` рестарт Claude Code session обязателен для подхвата нового layout.
- **Copy-mode users**: `git pull && ./install.sh --copy --force --yes`.
- **Cursor users**: добавить `--with-cursor` к invocation для нового target (`$HOME/.cursor/skills/`).

### Added

- **Codex CLI UX parity — native discoverability of Datarim artefacts (TUNE-0297).** `./install.sh --with-codex` now generates SKILL.md adapter wrappers (`~/.codex/skills/<name>/SKILL.md`) for every top-level source skill, restores Codex's bundled `.system/` skills from the TUNE-0296 backup, and emits a Codex-only catalogue manifest at `~/.codex/AGENTS.override.md` with three sections (Available Datarim Commands / Skills / Agents). `~/.codex/skills/` flips from symlink to a real directory under the new UX default; `detect_existing_topology` is now scope-aware so repeat runs do not trip the mixed-topology guard. The shared AGENTS.md symlink chain (~/.codex/AGENTS.md → source AGENTS.md → CLAUDE.md) is byte-stable by design — Codex-specific catalogue text lives only in the override file. Opt-out via the new `--no-codex-ux` flag (CI / bisect / baseline-topology debugging). Five new bats tests (T42 wrapper generation, T43 negative regression under `--with-claude`, T44 manifest + AGENTS.md byte-stability, T45 `.system/` restore + idempotency, T46 opt-out).
- **Multi-runtime parity for Codex CLI (TUNE-0296).** `./install.sh --with-codex` now symlinks `~/.codex/AGENTS.md → <repo>/AGENTS.md` (which is itself a symlink to `CLAUDE.md`), in addition to the existing seven directory symlinks (`agents/`, `skills/`, `commands/`, `templates/`, `scripts/`, `tests/`, `dev-tools/`). Codex CLI now reads the canonical Datarim ecosystem-router from the same source repo as Claude Code. The patch is gated on `runtime_name=codex` — `--with-claude` topology is unchanged (T41 regression guard in `tests/install-tune-0114.bats`).
- `tests/install-tune-0114.bats` — three new tests (T40 / T41 / T40b) covering AGENTS.md install / non-install and dry-run wording for both runtimes.
- `docs/how-to/multi-runtime.md` — operator-facing how-to: install both runtimes, verify topology, register the Coworker `codex` profile, and the troubleshooting recipe for the pre-existing `~/.codex/skills/.system/` bundled-skills conflict.

### Documentation

- `README.md` § Activate in Your Project — new subsection **«Optional: External CLI (`datarim` binary)»** (TUNE-0271 v2 doc-fanout). Explains that `./install.sh --with-claude` does **NOT** symlink the `datarim` binary used by non-interactive agents; the standalone CLI installer at `code/datarim/cli/install.sh` is opt-in (AAL 3) and must be run separately. Resolves the `zsh: command not found: datarim` discoverability gap reported post-archive.
- `docs/getting-started.md` § Installation — new subsection **«Optional: external `datarim` CLI»** mirroring the README pointer at the tutorial-mode reader funnel. Cross-link to `docs/cli.md` for the full reference (subcommands, exit codes, AAL 3 mitigations, kill-switch sentinel, audit retention).
- `docs/cli.md` — new section **«Backend listener requirement»** explaining that `datarim run` is an HTTP client only and the `127.0.0.1:8090` backend is `adnanh/webhook` (open-source Go binary, MIT, **not bundled**) reachable via the `dr-orchestrate` plugin. Documents the loopback-only (Tier 1) bind, the three-step stand-up recipe (`/dr-plugin enable dr-orchestrate` + install `webhook` + start with `-hooks ... -port 8090`), and clarifies that the listener is optional for Claude-Code-session users. Resolves the operator-discoverability gap surfaced post-archive («что это за сервер и почему я о нём не знаю»).
- `README.md` § Optional: External CLI — added heads-up block pointing at `docs/cli.md § Backend listener requirement` to close the same gap at the entry-level reader funnel.

## [2.19.0] — 2026-05-24

**Autonomous execution mode (`/dr-auto`).** New meta-command activates `documentation/mandates/autonomous-agents.md` (FB-1..8) + the L1 Inline Resolution Rule + autonomous-ops scope as default-on for the duration of one task cycle. Question Suppression Ladder (5 levels — codebase grep → runtime probe → MEMORY.md feedback → coworker delegation → operator) suppresses pipeline Q&A. L1 Class A gaps discovered mid-cycle close inline; L2+ / Class B gaps spawn backlog items; hard-gated actions (verbatim `autonomous-agents.md:30-32`) escalate to operator. Activated via env var `DATARIM_AUTO_MODE=1` + per-task file marker `datarim/.auto-mode-active`. Two modes: Continue (`/dr-auto {TASK-ID}` resume from snapshot) and Bootstrap (`/dr-auto "<free-text>"` full pipeline from `/dr-init`). Class B operating-model change — does not introduce new rules, only changes activation default of existing mandates.

### Added

- `commands/dr-auto.md` — canonical command, 8-step instructions, Continue + Bootstrap modes, hard-gated escalation contract.
- `skills/autonomous-mode/SKILL.md` — canonical contract: Question Suppression Ladder + L1 Inline Resolution Rule decision tree + Hard-gated Action Boundary (verbatim cite + cross-project boundary) + Failure modes.
- `dev-tools/classify-inline-gap.sh` — L1 Inline classifier (--files / --loc / --contract / --hard-gated → L1-A | L2+/B | HARD). Used by `/dr-do` under auto-mode.
- `tests/dr-auto-l1-inline-classifier.bats` — 11 test cases covering boundary at 50 LoC, multi-file, contract change, hard-gated override, usage errors.

### Changed

- All 7 pipeline commands (`dr-init`, `dr-prd`, `dr-plan`, `dr-do`, `dr-qa`, `dr-compliance`, `dr-archive`) — added `## /dr-auto Mode` section after `## Instructions`. Section describes stage-specific Q&A suppression hooks and references `skills/autonomous-mode/SKILL.md` § Question Suppression Ladder as canonical source.
- `commands/dr-help.md` — added `/dr-auto` row in the Pipeline Commands table.
- `docs/commands.md` — added `/dr-auto` row.
- `docs/getting-started.md` — new `## Autonomous Mode (/dr-auto)` section with Continue/Bootstrap modes, Ladder summary, L1 Inline Rule overview, when-to-use guidance, failure modes.
- `CLAUDE.md` — added `/dr-auto` row to commands table; updated command count `22 → 23 commands core`.
- `README.md` — added `/dr-auto` row to Commands section; updated count references `22 → 23 commands`.
- `VERSION` — `2.18.0 → 2.19.0`.

## [2.14.0] — 2026-05-22

**Business-facing archive and compliance report contract (TUNE-0255).** The archive and `/dr-compliance` report templates now answer the operator's question «что я просил и что вы сделали» in plain Russian, in four mandatory top-level sections in strict order — «Начальная задача», «Как решили», «Артефакты задачи», «Следующие шаги» — followed by an audit addendum under a `---` horizontal rule that carries the technical surface (`verification_outcome` mirror, AC table, lessons learned, operator handoff, related). The «Как решили» section is a single-level bullet list that maps every operator-brief bullet (in original order) to a quoted item + Russian status word («выполнено» / «частично» / «не выполнено» / «неприменимо» — never the schema enum) + one or two plain-language sentences; expectations from `tasks/{ID}-expectations.md` fold into the same list with marker «(уточнение брифа)». The previous top-level `## Выполнение ожиданий оператора` heading is retired — its content is folded into «Как решили». The same contract applies to `/dr-compliance` via a new canonical template.

### Added

- `templates/compliance-report-template.md` — new canonical template mirroring the archive shape (four operator-facing top sections + audit addendum carrying the 7-step verdict table, remaining risks, related links). Frontmatter: `task_id`, `date`, `verdict` (COMPLIANT / COMPLIANT_WITH_NOTES / NON-COMPLIANT), optional `scope`.
- `dev-tools/check-banlist-on-prose.sh` — fence-aware awk one-shot validator. Bash wrapper does argparse + path-traversal regex (`^[A-Za-z0-9._/-]+\.md$`). Awk one-shot skips YAML frontmatter (first `---` block) and honours `<!-- gate:literal -->` and `<!-- gate:example-only -->` fence markers; tokenises ASCII tokens of length ≥3, lowercases, looks up `skills/human-summary/whitelist.txt` then `skills/human-summary/banlist.txt`. Exit 0 clean / 1 offences (`file:line:token`) / 2 usage. Shellcheck `-S warning` clean.
- `tests/tune-0255-archive-business-structure.bats` — 10 cases. Guard the four-section canonical order in `archive-template.md`, the `dr-archive.md` Step 2 mapping instructions, the expectations-fold marker, audit-addendum invariants, the four Russian status words, the schema-enum prohibition, the no-tables / single-level-bullets rules, the banlist-clean check on the template, and the validator's exit-0 contract.
- `tests/tune-0255-compliance-template-shape.bats` — 4 cases. Guard the compliance template shape, the skill/command cross-link, the validator pass on the template, and the frontmatter fields.

### Changed

- `templates/archive-template.md` — rewritten under the four-section + audit-addendum layout. Frontmatter and `verification_outcome` contract unchanged. The top layer carries «Начальная задача», «Как решили», «Артефакты задачи», «Следующие шаги»; the audit addendum below the `---` rule carries `### verification_outcome`, `### Acceptance Criteria`, `### Lessons Learned`, `### Operator Handoff`, `### Related`. The `Operator Handoff` section moved from a top-level placement to the audit addendum (the existing structural guard on the `Operator Handoff` heading remains green).
- `commands/dr-archive.md` Step 2 — rewritten under the new contract. The placeholder strings «Task summary / Implementation details / Reflection insights» and the explicit `## Выполнение ожиданий оператора` block were removed. The new block enumerates the four top sections in strict order, the audit addendum with its five sub-sections, the expectations fold-into-«Как решили» semantics with the «(уточнение брифа)» marker, and the no-tables / no-anglicisms rules. Status-word translations preserved. Step 0.05 and Step 8 (Human Summary) updated to reference the new source sections.
- `commands/dr-compliance.md` Step 7 — rewritten to reference `templates/compliance-report-template.md`. The same four-section + audit-addendum contract applies; the 7-step verdict table inside the addendum is wrapped in `<!-- gate:literal -->` so English column headings bypass the banlist.
- `skills/compliance/SKILL.md § Output` — rewritten to reference the new template and the four-section contract.
- `skills/human-summary/SKILL.md` — new `## See also` section linking the shared banlist to the archive and compliance templates and to `dev-tools/check-banlist-on-prose.sh`.
- `VERSION` 2.13.0 → 2.14.0; touchpoints across `CLAUDE.md`, `README.md`, `Projects/Datarim/{CLAUDE,README}.md`, `Projects/Websites/datarim.club/config.php` aligned (zero residual `2.13.0` outside the historical changelog entry).

### Removed

- `tests/tune-0210-archive-expectations-section.bats` — retired. T6-T10 ported into `tests/tune-0255-archive-business-structure.bats` (status-word / no-tables / banlist / forbid-enum guards). T1-T5 retired because the `## Выполнение ожиданий оператора` heading was removed from the template.

### Migration notes

- Existing `archive-*.md` documents under `documentation/archive/` are grandfathered — no rewrite is required, the new contract applies to archives written after 2.14.0.
- Consumers reading the archive shape should switch their parsers to expect the new top four sections; the legacy `## Outcome / ## Verification Summary / ## Final Acceptance Criteria` placement is no longer present in the canonical template.
- Operators who relied on the explicit `## Выполнение ожиданий оператора` heading will now find the same content folded into the «Как решили» list with the marker «(уточнение брифа)» appended to each expectation-derived item.

## [2.13.0] — 2026-05-21

**Per-task stage snapshots (TUNE-0254).** Every `/dr-*` command now persists its final operator-visible response (Summary + Gate Results + CTA) to `datarim/snapshots/{TASK-ID}.snapshot.md` with overwrite semantics, mkdir-based atomic lock, `chmod 600`, and an 8 KB hard cap with explicit truncation marker. Producer side wired through a single touchpoint — `skills/cta-format/SKILL.md § Snapshot Emission` — instead of per-command patches. Consumer side: `/dr-continue` Step 2.5 (`SNAPSHOT-FIRST READ`) and `/dr-orchestrate` Step 2 (`Snapshot-First Resume`) read the snapshot before any other context and emit a replay-prompt with the recommended CTA + bilingual (RU + EN) autonomy reminder + literal `done before:` block. At `/dr-archive` Step 0.95 the snapshot is moved (not deleted) to `documentation/archive/<subdir>/snapshots/{TASK-ID}-final-stage.md` via the existing `prefix_to_area()` resolver, so the final stage card remains grep-able in the archive.

### Added

- `scripts/lib/snapshot-writer.sh` — producer library with `write_stage_snapshot`. Concurrent-safe via `acquire_plugin_lock` mkdir-based atomic lock (env-var `DR_SNAPSHOT_LOCK_TIMEOUT`, default 60). Byte-accurate truncation via `wc -c` + `head -c`; UTF-8 codepoint safety preserved by piping the truncated chunk through `iconv -c` to drop any trailing partial multibyte sequence (final size may shrink by ≤3 bytes — well within the 8192 cap). TASK-ID regex anchor `^[A-Z][A-Z0-9-]+-[0-9]{4,5}$` for path-traversal defence.
- `dev-tools/check-stage-snapshot-on-exit.sh` — validator with three modes (`--task`, `--validate-frontmatter`, `--self-test`); exit codes 0/1/2/3. Rejects symlinks at the snapshot path (exit 2 «malformed») symmetric with writer-side T-7 pre-unlink — closes shared-workspace attack surface where a co-agent could substitute a symlink to inline arbitrary file contents into the replay-prompt.
- `skills/stage-snapshot-writer/SKILL.md` — producer contract (invoked from `cta-format.md § Snapshot Emission`).
- `skills/dr-continue-snapshot-replay/SKILL.md` — consumer contract with three worked examples covering CTA selection (L3+ few checks → `/dr-verify`; L3+ saturated → `/dr-do`; L1/L2 do_done → `/dr-archive`).
- `docs/how-to/stage-snapshots.md` — operator how-to (first Diátaxis how-to category file in `docs/`).
- 12 new bats suites (51 cases): `stage-snapshot-{writer-overwrite, frontmatter-schema, size-cap, flock-race, shellcheck, cta-format-integration, cleanup-on-archive, utf8-truncation, symlink-rejection}`, `dr-{continue,orchestrate}-snapshot-replay`, `dr-archive-snapshot-move`. Combined with the 39 regression cases in `tests/cta-format.bats`, the snapshot-touched sweep totals 90/90 green.

### Changed

- `skills/cta-format/SKILL.md` — new terminal sub-section `§ Snapshot Emission` (single producer touchpoint for all 15 `/dr-*` commands). All 39 existing `cta-format.bats` cases unchanged (additive contract).
- `commands/dr-continue.md` — new Step 2.5 `SNAPSHOT-FIRST READ` that stops the downstream Read pipeline when a valid snapshot is present and silently falls through to legacy behaviour otherwise (no warning lines).
- `plugins/dr-orchestrate/commands/dr-orchestrate.md` — `Snapshot-First Resume` block ahead of `semantic_parser.sh`; `recommended_next` passed to `subagent_resolver.sh` as `--hint` (hint, not constraint). Цикл renumbered 1 → 6.
- `commands/dr-archive.md` — new Step 0.95 `STAGE-SNAPSHOT MOVE-TO-ARCHIVE` (move-not-delete via `prefix_to_area`).
- `skills/init-task-persistence/SKILL.md` — `stage-snapshot` added to the per-task artefact roster (sibling to init-task + expectations-checklist).
- `.gitignore` — `datarim/snapshots/` added (mirrors `datarim/qa/` pattern).
- `docs/getting-started.md` — new `§ Context Management (v2.13.0+)` block; `docs/skills.md` skill count 45 → 47; `docs/commands.md` `/dr-continue` row mentions Step 2.5.
- `VERSION` 2.12.0 → 2.13.0; touchpoints across `CLAUDE.md`, `README.md`, `Projects/Datarim/{CLAUDE,README}.md`, `Projects/Websites/datarim.club/config.php` aligned (zero residual `2.12.0` outside the historical `docs/evolution-log.md` entry).

### Class B (public surface — `datarim.club`)

- `pages/changelog.php` v2.13.0 entry (feat × 4 + notes).
- `data/skills/stage-snapshot-writer.php`, `data/skills/dr-continue-snapshot-replay.php` (EN + RU short + body).
- `content/en.php`, `content/ru.php` — skill counts and UI strings updated.
- Deploy via `cd Projects/Websites && ./deploy.sh datarim.club` remains an operator step (hard-gated cross-org rsync).

## [2.11.1] — 2026-05-16

**Advisory V-AC pre-flight against ecosystem mandates.** `/dr-prd` Step 5 (pre-save validation gates) gains a third bullet that runs `dev-tools/check-v-ac-mandate-preflight.sh` against the draft PRD. The script extracts V-AC / Verification / Success Criteria lines and greps each against `dev-tools/public-surface-forbidden.regex` (the same contract surface consumed by `public-surface-lint.sh`). On match — advisory `WARNING:` line on stdout; the gate is non-blocking (always exits 0). Surfaces a V-AC ↔ Public Surface Hygiene conflict at PRD-time, not later in the pipeline.

### Added

- `dev-tools/check-v-ac-mandate-preflight.sh` — pure-bash advisory linter. Args: `--prd FILE` (required), `--regex FILE` (default sibling contract surface), `--report`, `--help`. Exit codes: 0 = scan complete, 2 = usage error. No mutation, no network, no `eval`.
- `commands/dr-prd.md` Step 5 — third pre-save bullet "V-AC ecosystem-mandate alignment" wired into the existing two-bullet gate sequence.

### Tests

- `tests/tune-0228-prd-v-ac-mandate-preflight.bats` — eight scenarios: forbidden literal in V-AC (exit 0 + WARNING), forbidden literal in `reflection-*` form, safe V-AC content (silent), PRD without Success Criteria section (silent no-op), missing PRD path (exit 2), missing regex path (exit 2), forbidden literal outside V-AC scope (silent), consumer-extended regex via `--regex` override (WARNING — proves contract surface reuse).

## [2.11.0] — 2026-05-16

**Agent autonomy restored on `/dr-init` and `/dr-archive`.** Symmetric revert of the operator-only contract introduced in 2.10.0: the `disable-model-invocation: true` frontmatter flag, the 🔒 lock-emoji in H1 and table rows, the Operator-only marker blockquote, the planner/compliance STOP-rule, the `cta-format.md § Operator-only commands` section, and the Mermaid `classDef operatorOnly` styling have all been removed on both commands per the FB-rules (Autonomous Agent Operating Rules) mandate. Structural guards — the `pre-archive-check.sh` schema gate + staged-diff audit at Step 0.1, the `datarim-doctor.sh --quiet` probe at `/dr-init` Step 2.4, the blob-swap recipe, the prefix → archive-subdir routing, and the Operator Handoff section template — remain enforced in code and are verified by a new regression bats.

### Changed

- `commands/dr-archive.md`, `commands/dr-init.md`: frontmatter flag removed; H1 dropped the 🔒 prefix and the «(Operator-only)» suffix; the Operator-only marker blockquote was rewritten as a neutral «Contract» blockquote that names the in-code guards.
- `commands/dr-help.md`: the 🔒 badge and «operator-only (agents cannot invoke)» annotation removed from both pipeline-table rows.
- `commands/dr-compliance.md`: Next-Steps CTA now points to plain `/dr-archive {TASK-ID}` without the operator-only sentence.
- `agents/planner.md`, `agents/compliance.md`: the «Operator-only gates (STOP rule)» paragraphs were removed without replacement; agents now treat both lifecycle commands as regular slash commands invokable via the Skill tool.
- `skills/cta-format/SKILL.md`: the «Operator-only commands» section and the 🔒 badge convention were removed.
- `skills/visual-maps/pipeline-routing.md`: the Mermaid `classDef operatorOnly`, the `class Init,Archive… operatorOnly` binding, and the node-colour legend paragraph were removed.
- `docs/pipeline.md`: Stage 1 and Stage 8 headers dropped the 🔒 prefix and the «(operator-only)» suffix; the Operator-only blockquotes were removed.

### Tests

- `tests/operator-only-commands.bats` renamed to `tests/no-operator-only-on-init-archive.bats`; all 13 assertions inverted from «marker present» to «marker absent» so the same surfaces stay tracked and a red test fires if the operator-only contract drifts back in.
- New `tests/init-archive-structural-guards.bats` (9 invariants) — asserts that `pre-archive-check.sh`, `datarim-doctor.sh`, PRE-ARCHIVE CLEAN-GIT CHECK header, blob-swap recipe, Archive Area Mapping, Operator Handoff section, STRUCTURAL COMPLIANCE CHECK and WORKSPACE CROSS-TASK HYGIENE CHECK references remain in place after the relaxation.

## [2.9.0] — 2026-05-14

**Init-task Q&A auto-append.** Extends the v2.8.0 init-task persistence contract: every operator clarification round captured by a pipeline command now lands in `tasks/{TASK-ID}-init-task.md § Append-log` as a structured Q&A block. When the operator does not answer, the agent decides autonomously (FB-1..FB-5 of the Autonomous Agent Operating Rules) and records the rationale alongside the decision; `/dr-qa` Layer 3b verifies every agent-decision against the implementation and blocks the overall verdict on any unclosed cross-wish conflict.

### Added — Q&A round-trip contract (init-task auto-append)

- Extended skill `init-task-persistence` with a new `## Q&A round-trip contract` section (block format, mandatory subheadings, `Decided by: operator|agent` semantics, ≥50-char rationale on agent decisions, conflict-routing rules, legacy fallback).
- New utility `dev-tools/append-init-task-qa.sh` — atomic Q&A block append with mkdir-based per-task lock (macOS-portable), temp-file + `mv` write, realpath boundary check, 100 KB per-file size cap, and Security Mandate § S1 file-only free-form input contract.
- Extended validator `dev-tools/check-init-task-presence.sh` with `validate_qa_blocks` — finds `### <ISO> — Q&A by /dr-<stage> (round N)` blocks, asserts five mandatory subheadings, allowed `Decided by` enum, and ≥50-char `Decision rationale` body when `Decided by: agent`.
- Six pipeline commands wired with an `APPEND Q&A IF ANY` step (`/dr-prd`, `/dr-plan`, `/dr-design`, `/dr-do`, `/dr-qa`, `/dr-compliance`); `/dr-init` and `/dr-archive` stay read-only by contract.
- `/dr-qa` Layer 3b gains a `Q&A round-trip verification` sub-section with two checks: agent-decision implementation grep + Conflict closure verification; an unclosed Conflict raises Layer 3b verdict BLOCKED and routes the task to `/dr-do --focus-items <wish_id>`.
- Regression coverage: 18 bats cases in `tests/tune-0216-qa-roundtrip.bats` (six phases — skill / validator / utility / commands / Layer 3b / legacy fallback).

## [2.8.0] — 2026-05-14

**Operator-memory pipeline upgrade.** Seven related improvements ship together under the umbrella of «remember what the operator asked for, across the full pipeline»: verbatim init-task persistence, operator wishlist with verification gate, browser-based frontend QA, plain-language operator recap on three commands, archive section that mirrors the wishlist outcome, refreshed visual maps, and a coherent docs/site fanout. Backwards-compatible for legacy tasks via a 30-day rolling soft window; the new gates default to `info`-severity advisories that never block legacy pipelines.

### Added — Init-task persistence (F1)

Every `/dr-init` now writes a per-task `init-task.md` with a closed-schema frontmatter and a verbatim `## Operator brief` section. Every later pipeline command MUST read this file and append-log block before its first action; divergences between the operator's stated intent and the planned/implemented work are recorded in the task-description's Implementation Notes.

- New skill `init-task-persistence` (12-field frontmatter, append-log semantics, operator-only writes).
- New validator `dev-tools/check-init-task-presence.sh` (30-day rolling soft window, info < 30 d, warn ≥ 30 d, never blocker for legacy tasks).
- Nine pipeline commands read init-task at first step.
- Regression coverage: 13 bats cases.

### Added — Expectations checklist + verification gate (F2 + F3)

`/dr-prd` (L3-L4) and `/dr-plan` (L2 without PRD) write an operator-readable wishlist in plain Russian; `/dr-qa` Layer 3b and `/dr-compliance` Step 5b verify the checklist; missed items without operator override route the task back to `/dr-do --focus-items <wish_ids>` via the FAIL-Routing CTA.

- New skill `expectations-checklist` (Option B schema: flat markdown, kebab-slug wish_id with cyrillic, История статусов running log, Текущий статус enum, override line ≥10 chars).
- New validator `dev-tools/check-expectations-checklist.sh` with `--task` / `--verify` / `--all` modes; cyrillic wish_ids round-trip through shell arguments safely.
- New Layer 3b in `/dr-qa` between Layer 3 (plan) and Layer 4 (code) — FAIL makes the overall verdict BLOCKED regardless of other layers.
- Regression coverage: 16 + 8 bats cases.

### Added — Browser-based frontend QA (F4)

When a task changes any frontend markup, `/dr-qa` Layer 4f resolves an available browser tool, acquires a per-task lock, opens the local dev surface, and writes screenshot + trace + summary into `datarim/qa/playwright-{TASK-ID}/run-<ISO-ts>/`. Skipped silently for non-frontend tasks. Three headed modes: default headless, lenient `--headed` (no display ⇒ finding + fall through), strict `--headed-strict` (no display ⇒ exit 2).

- New skill `playwright-qa` (frontend touch detection, resolution chain CLI → MCP → env-browser, headed semantics, artefact layout).
- New tool `dev-tools/detect-playwright-tooling.sh` with `--require` / `--json` / `--headed` / `--headed-strict`, `DATARIM_PLAYWRIGHT` env override, path-traversal guard, mkdir-fallback lock.
- Regression coverage: 15 bats cases.

### Added — Plain-language reports across `/dr-qa`, `/dr-compliance`, `/dr-archive` (F5, absorbs TUNE-0195)

All three operator-facing commands end with a four-sub-section recap («Что было сделано», «Что получилось», «Что не получилось / осталось открытым», «Что дальше») between the technical block and the CTA block. Banlist (50 anglicism tokens) + whitelist (30 universal terms — `JSON`, `OAuth`, `HTTP`, `CLI`, `RFC`, `CI/CD`, …) + per-paragraph `<!-- gate:literal -->` escape hatch (≤ 2 fenced paragraphs per summary). Severity ladder: 1st offence ⇒ info, 3rd ⇒ warn, 5th ⇒ block. Archive documents written before this contract are grandfathered and never re-validated.

- New skill `human-summary` (four sub-headings, 150–400 word budget, per-caller mutability, banlist + whitelist + escape hatch, severity ladder, RU and EN examples).
- New sibling files `skills/human-summary/banlist.txt` and `whitelist.txt`.
- New Step 8 in `/dr-qa`, `/dr-compliance`, `/dr-archive` — uniform contract; archive variant is chat-only (archive document is the permanent record).
- Regression coverage: 24 bats cases.

### Added — Archive expectations section (F6)

Every `archive-{ID}.md` carries a new `## Выполнение ожиданий оператора` section between Final Acceptance Criteria and Known Outstanding State. Each operator wish is rendered as a single-level bullet with the plain-language status word (`выполнено` / `частично` / `не выполнено` / `неприменимо` — never the raw schema enum) and one or two sentences of comment sourced from the most recent История статусов reason. No tables; banlist applies; missing expectations file ⇒ explicit «Чек-лист ожиданий не заводился» line preserves the canonical archive shape.

- `templates/archive-template.md` carries the section placeholder.
- `commands/dr-archive.md` Step 2 enumerates the mandatory section, status-word translation, no-tables + no-anglicisms rules.
- Regression coverage: 10 bats cases.

### Changed — Visual maps refreshed with new artefact and skill nodes

The fragment-index visual maps gain three new artefact nodes (`init-task`, `expectations`, `playwright-run`) in a new «Artifact Flow Across the Pipeline» diagram, four new skill nodes (`init-task-persistence`, `expectations-checklist`, `playwright-qa`, `human-summary`) in the Agent ↔ Skill dependency graph, and Layer 3b + Layer 4f branches in the `/dr-qa` stage flow.

- `skills/visual-maps/SKILL.md` fragment descriptions updated.
- `skills/visual-maps/pipeline-routing.md` carries a new 10-node Artifact Flow Mermaid block (under the 25-node cap).
- `skills/visual-maps/stage-process-flows.md` updates `/dr-prd`, `/dr-plan`, `/dr-qa` flows.
- `skills/visual-maps/utility-and-dependencies.md` wires four new skill nodes to relevant agents.
- Regression coverage: 18 bats cases.

### Changed — Skill count

Framework now ships **45 skills** (was 41 — +4 from this release: `init-task-persistence`, `expectations-checklist`, `playwright-qa`, `human-summary`). All consumer surfaces (`CLAUDE.md`, `README.md`, `docs/skills.md`, public site) brought to the same count.

## [2.7.0] — 2026-05-13

**Two operator-facing surface improvements ship together.** `/dr-init` gains a topic-overlap advisory against the pending backlog; `/dr-compliance` and `/dr-archive` emit a plain-language operator recap after their technical block. Both are non-blocking surface additions — pipeline ordering, complexity routing, and existing exit-code contracts remain unchanged.

### Added — `/dr-init` Step 2.5b · Topic Overlap Advisory

Detects when a fresh task description overlaps in topic with **pending backlog items** (orthogonal to Step 2.5, which catches foreign task IDs in pending diffs). Recurrence motivating the gate: two backlog IDs spawned for one deliverable when an earlier pending item escaped notice during a fresh `/dr-init`. Advisory only — non-blocking, `exit 0` by contract — so operators see a soft warning and choose `duplicate` / `refine-scope` / `orthogonal` before committing.

- **New detector `dev-tools/check-topic-overlap.py`** — Python 3 stdlib only, no pip dependencies. RU + EN tokenisation, hand-curated stopword corpora under `dev-tools/data/stopwords-{en,ru}.txt` (≥200 entries each, includes Datarim domain noise), crude suffix stemmer, top-N significant stems against pending backlog titles. Output formats: `text` (operator-readable, default) and `json` (structured matches with `task_id`, `title`, `matched`, `overlap_count`). `--include-status` (default `pending`) lets pilots scan `in_progress` items too for self-overlap demos.
- **`commands/dr-init.md`** — Step 2.5b inserted after the existing workspace-hygiene check. Skips silently when `python3` is absent, `backlog.md` empty of `pending` items, or detector missing (older install). Non-tty / CI runs capture stdout into the step report and never prompt.
- **Regression coverage:** `tests/dr-init-topic-overlap.bats` (PRD cases a/b/c — overlap surfaced, orthogonal not flagged, RU+EN mixed), `tests/dr-init-topic-overlap-fp-budget.bats` (FP rate <10% on 30-item orthogonal corpus + TP rate ≥4/5 on known-overlap probes), `tests/dr-init-topic-overlap-latency.bats` (≤300 ms on a 500-item synthetic backlog, measured via `time.perf_counter` for portability across macOS / Linux).
- **Notes:** Class B operating-model change — surface lives in `dr-init` only. No new runtime dependency: `python3` is already present on every Datarim consumer that exercises any existing python-fenced skill, and Step 2.5b skips silently when absent.

### Added — Human-readable operator recap after `/dr-compliance` and `/dr-archive`

A new skill defines a 4-sub-section recap (what was done / what worked / what didn't work or is still open / what's next) that both operator-facing commands now emit between their technical block (verdict / archive write) and the CTA block. The recap follows the operator's most recent message language (Russian default for Arcanada consumers, English otherwise), bans tables and jargon, and is capped at 150–400 words. The technical output is unchanged.

- **`skills/human-summary/SKILL.md`** — contract: 4 fixed sub-headings, length budget 150–400 words, anti-patterns (tables, English loanwords in Russian text, bare task IDs, multi-level nested lists, acronyms without expansion, emoji, mixed-language summaries), RU and EN mini-examples.
- **`commands/dr-compliance.md` Step 8 — HUMAN SUMMARY.** Runs on every verdict; on NON-COMPLIANT the «what didn't work» sub-section carries the failure detail in plain language and «what's next» mirrors the FAIL-Routing CTA without command syntax.
- **`commands/dr-archive.md` Step 8 — HUMAN SUMMARY.** Sourced from the just-written archive document plus the reflection file. Chat-only — archive and reflection are not mutated.
- **`tests/test-human-summary-contract.bats`** — 9 spec-regression tests guarding skill existence, four mandated sub-headings, RU+EN mini-examples, length budget declaration, and cross-references from both commands.

## [2.6.1] — 2026-05-12

**`/dr-doctor` recognises three additional legacy formats.** Bug fix completes the schema-migration surface that earlier passes left silently broken on real-world repos. Pass 1 regex extended to compound IDs + optional trailing colon; new Pass 7 strips one-line HTML-comment archive notes when the cited archive file exists; new Pass 0 rejects misplaced `## Backlog` sections inside `tasks.md`.

### Added

- **Pass 0 — `## Backlog` reject in `tasks.md`** (`scripts/datarim-doctor.sh`, `skills/datarim-doctor/SKILL.md`). Detects `^## Backlog$` header inside `tasks.md`; emits finding `'## Backlog' section forbidden in tasks.md — move bullets manually to backlog.md` and exits 1 in dry-run mode. `--fix` does NOT auto-migrate (cross-task hunk corruption risk); operator manually relocates bullets.
- **Pass 7 — HTML-comment archive notes verified-strip** (`scripts/datarim-doctor.sh`, `skills/datarim-doctor/SKILL.md`). Recognises `<!-- {ID} {archived|cancelled|superseded|closed|dropped} {YYYY-MM-DD} → documentation/archive/{area}/archive-{ID}.md (...) -->`. Strips line iff the cited archive file exists; otherwise preserves with WARN. Path-traversal guard via `validate_relpath`; filename-match guard requires basename = `archive-{ID}.md` to prevent cross-ID strip. Idempotent.

### Changed

- **Pass 1 regex** — compound IDs (`PREFIX-NNNN-FOLLOWUP-slug`) and optional trailing colon now accepted. Updated touchpoints: `extract_ids`, `extract_block` awk, `extract_title`, pre-fix `PARSED_COUNT`, `migrate_file` guard, Pass 4 awk. Backwards-compatible with canonical `### PREFIX-NNNN:` shape.
- **`extract_title`** — synthesises title from compound suffix when block header has no trailing text. Strips literal `FOLLOWUP-` token, replaces hyphens with spaces, sentence-cases first character; appends « follow-up » suffix when the literal `FOLLOWUP` segment appeared in the ID.
- **`ONELINER_RE`** — accepts compound IDs in both the bullet ID position and the description-file pointer (`tasks/{ID}-task-description.md`). Restores write/read symmetry — Pass 1 migration output now passes the schema gate.
- **`EMITTED_COUNT` post-write invariant regex** — accepts compound IDs. Without this, the data-loss safety contract restored from backup on every compound-ID migration.

### Tests

- 4 new bats cases covering compound-ID block migration, headerless-fallback firing under prior manual-migration marker carry-over, Pass 7 verified-strip + idempotence, Pass 0 reject. Existing cases unchanged. Total 52/52 green. `shellcheck -S warning` zero.

## [2.3.0] — 2026-05-11

**First non-core plugin — `dr-orchestrate` Phase 1 (Lean tmux Runner).** TUNE-0164 ships the Datarim plugin reference implementation on top of TUNE-0101 plugin system: tmux-driven self-running pipeline runner with security floor (whitelist + 0x1b escape block + 500 ms / 60 s cooldown + 5-violations/hr → 1 h pane block, fail-closed), YAML secrets backend (mode-0600 enforced), JSONL audit with hash-only matched text. Phase 1 covers V-AC 1–15 (lean rule-based runner). Phase 2 (TUNE-0165) adds subagent inference + Telegram bridge; Phase 3 (TUNE-0166) adds auto-learning + 24 h re-validation.

### Added

- **TUNE-0164 — `plugins/dr-orchestrate/`** _(NEW plugin, 13 files)_ — first non-core plugin shipping with the framework.
  - `plugin.yaml` — schema_version 1 manifest (id `dr-orchestrate`, version `0.1.0`, category `commands`).
  - `scripts/plugin.sh` — hook dispatcher (`dispatch on_cycle [--dry-run]`, `dispatch on_tune_complete`, `get_autonomy → 1`).
  - `scripts/cmd_run.sh` — `dr-orchestrate run` entry. bash-4+ + tmux-1.7+ preflight; single iteration; default audit at `~/.local/share/datarim-orchestrate/audit-YYYY-MM-DD.jsonl`.
  - `scripts/tmux_manager.sh` — session/pane CRUD (`session_init`, `pane_split`, `pane_kill`, `pane_send`, `pane_capture`, `tmux_version_check`).
  - `scripts/security.sh` — fail-closed security floor: whitelist `[a-zA-Z0-9 _./:=@-]`, byte-0x1b escape block, two-layer cooldown (`micro` 500 ms, `decision` 60 s), violation ledger, 1 h pane block on the 5th violation/hr.
  - `scripts/secrets_backend.sh` — YAML get with 0600 mode enforcement; Vault stub (Phase 2).
  - `scripts/audit_sink.sh` — `emit` JSONL append, `make_event` canonical schema (`timestamp, matched_text_hash, command, exit_code, duration_ms, pane_id`); OpsBot stub (Phase 2).
  - `scripts/semantic_parser.sh` — Phase 1 stub returning rule-based confidence for `/dr-{init,prd,plan,do,qa,archive}`.
  - `commands/dr-orchestrate.md` — command surface markdown.
  - `tests/*.bats` — 6 bats files covering V-AC 1–15.
  - `README.md` — plugin-level usage doc.
  - `user-config.template.yaml` — operator config template (gitignored when copied to `user-config.yaml`).
- **TUNE-0164 — `Projects/Websites/datarim.club/data/commands/dr-orchestrate.php`** _(NEW)_ — site command page (EN+RU, lifecycle, security summary).

### Changed

- **TUNE-0164 — `CLAUDE.md` § Commands** — added `/dr-orchestrate run` row (Plugin stage); commands count footer now `22 commands core + 1 plugin`.
- **TUNE-0164 — `README.md` § Plugin system** — added “Reference plugin: dr-orchestrate (v2.3.0+, TUNE-0164)” bullet.
- **TUNE-0164 — `docs/plugin-author-guide.md`** — appended “Reference Plugin: dr-orchestrate” section pointing at the new plugin as the canonical example.
- **TUNE-0164 — `.gitignore`** — added `plugins/dr-orchestrate/user-config.yaml` (operator-supplied secret).
- **TUNE-0164 — `VERSION`** 2.2.0 → 2.3.0 (minor — first non-core plugin).

### Notes

- Phase 1 ships `key_injection: false` by default; the operator must opt in via `user-config.yaml` to enable any `tmux send-keys`.
- Audit sink raw text is never persisted — `matched_text_hash` (sha256) is the only representation of pane content (V-AC-12).
- bats tests source the helper scripts and run on bash 3.2 (mac system); `cmd_run.sh` enforces a bash-4+ floor at runtime.

## [2.2.0] — 2026-05-10

**Documentation Taxonomy Mandate — Diátaxis adoption ecosystem-wide.** TUNE-0161 ships `skills/diataxis-docs/SKILL.md` as single source of truth for the four-category contract (tutorials / how-to / reference / explanation). `/dr-init` scaffold default flips to 4-category split with auto-mapped legacy stubs. `/dr-optimize` Step 6 detects drift via filesystem-presence + ≥3 docs threshold. Hard CI gate deferred to backlog after ≥3 live consumers.

### Added

- **TUNE-0161 — `skills/diataxis-docs/SKILL.md`** _(NEW)_ — Diátaxis taxonomy mandate: 4 closed categories (tutorials / how-to / reference / explanation), mapping table for legacy types (architecture / testing / deployment / gotchas / faq / glossary / troubleshooting / examples), exemption list (research-only / archive / vault / inbox / scratch), 6 anti-patterns. Stack-agnostic (no SSG/CMS lock-in).
- **TUNE-0161 — `templates/docs-diataxis/{tutorials,how-to,reference,explanation}/README.md`** _(NEW, 4 stub files)_ — per-category onboarding stubs ("when to write here" / "when NOT to write here" / naming convention) for `/dr-init` scaffold.
- **TUNE-0161 — `/dr-optimize` Step 6 — Diátaxis docs drift detector** _(commands/dr-optimize.md)_ — filesystem-presence + threshold ≥3 docs check (Bash; Step 6a), exemption-aware. On drift proposes `INFRA-* — Diátaxis docs reorg` in backlog. Soft warning only; hard CI gate deferred.
- **TUNE-0161 — `code/datarim/CLAUDE.md` § Documentation Taxonomy Mandate** — framework-level mandate section (between Security Mandate and Defensive Invariants), pointing to skill as single source of truth.

### Changed

- **TUNE-0161 — `skills/project-init/SKILL.md` Step 4** — scaffold default replaces flat `docs/{architecture,testing,deployment,gotchas}.md` with `docs/{tutorials,how-to,reference,explanation}/` 4-category split. Legacy stubs auto-mapped per skill mapping table: testing/deployment/gotchas → `how-to/`, architecture → `reference/`. Backwards-compat smooth (idempotency rule preserves existing files).
- **TUNE-0161 — `templates/project-docs-stubs.md`** — File-headers updated to Diátaxis paths (`docs/how-to/testing.md` etc.); architecture stub moved under `docs/reference/`. Mapping decision documented in template header.
- **TUNE-0161 — VERSION** 2.1.0 → 2.2.0 (minor — new feature + new contract artifact).

### Notes

- **TUNE-0161 — Public surface scan (Class B):** workspace `<workspace>/CLAUDE.md` § Documentation Taxonomy Mandate added; `datarim.club` site (skill page + getting-started + changelog + content counts + config version) updated in same release.
- **TUNE-0161 — First consumer reframe:** TUNE-0117 (Diátaxis reorg для `datarim.club`) cross-linked as first consumer of the framework mandate.
- **TUNE-0161 — Hard CI gate** intentionally deferred to a separate backlog item (`INFRA-* — Diátaxis CI gate enforcement`), trigger: ≥3 live consumers post-mandate. Same detector flips from soft warning to `exit 1`.

## [2.1.0] — 2026-05-10

**Self-Verification v2 — tri-layer architecture + zero-flag UX.** TUNE-0144 (PRD-TUNE-0137 v2 Phase 2) ships the tri-layer pipeline; TUNE-0155 closes the zero-flag UX gap with a 6-step provider auto-resolution chain. Plus a batch of Class A reflection applies from consumer reviews and TUNE-0114 follow-ups.

### Added

- **`/dr-verify` tri-layer architecture** _(TUNE-0144)_ — Layer 1 deterministic floor (`dev-tools/dr-verify-floor.sh`, pure shell, zero LLM cost) + Layer 2 cross-model peer-review (DeepSeek default via `coworker`, ~14× cheaper than Sonnet, clean external context — no self-agreement bias) + Layer 3 native runtime dispatch (Claude 3-agent canonical; Codex single-prompt demoted to `[experimental]` fallback retained for parity). Findings carry an explicit `source_layer` tag (`floor` / `peer_review` / `dispatch`) and dedupe across layers prefers earlier-source findings.
- **Provider auto-resolution chain** _(TUNE-0155)_ — `dev-tools/resolve-peer-provider.sh` 6-step chain (CLI → per-project `./datarim/config.yaml` → per-user XDG `~/.config/datarim/config.yaml` → coworker `--profile code` default → cross-Claude-family subagent fallback → same-model isolated last resort). Closes the zero-flag UX gap: `/dr-verify {TASK-ID}` runs end-to-end without an explicit `--peer-provider` flag.
- **Cross-Claude-family fallback** _(TUNE-0155)_ — `agents/peer-reviewer.md` (NEW Sonnet-tier subagent) dispatched at chain step #5 when no external provider is configured. Covered by Claude subscription, no per-user external API key required. Three-tier `peer_review_mode` taxonomy: `cross_vendor` / `cross_claude_family` / `same_model_isolated`.
- **`templates/datarim-config.yaml`** _(TUNE-0155, NEW)_ — per-project datarim-config schema (peer-review provider, cost cap, AAL targets, runtime preferences). Supports per-project (committed) vs per-user XDG (uncommitted) precedence; whitelist `deepseek | moonshot | openrouter | sonnet | haiku | opus | none` blocks malicious-PR typosquat injection.
- **`templates/archive-template.md`** _(TUNE-0144, NEW canonical)_ — adds `verification_outcome` block schema (`caught_by_verify`, `missed_by_verify`, `false_positive`, `n_a`, `dogfood_window`) — single source of truth for prospective dogfood measurement. `/dr-archive` Step 2 instructs operator to fill the block.
- **Token-cost tooling** _(TUNE-0144 + TUNE-0155)_ — `dev-tools/measure-invocation-token-cost.sh` (per-task aggregation from `~/.local/state/coworker/log/<YYYY-MM-DD>.jsonl`, OpenTelemetry-style dotted keys, provider breakdown) + `dev-tools/measure-prospective-rate.sh` (archive frontmatter aggregator with per-mode rate keys: `cross_vendor_rate`, `cross_claude_family_rate`, `same_model_isolated_rate`; emits `decision_hint` at threshold review).
- **JSONL emission discipline (Layer 2 reviewer prompts)** _(TUNE-0155)_ — `skills/self-verification/SKILL.md` § Layer 2 mandates suppression of PASS-as-finding entries: findings array carries only defects or incorrect-premise items. Compress confirmations into a final-line summary.
- **`/dr-plan` Step 6.5 — PRD AC verification command smoke-check** _(TUNE-0155)_ — every PRD AC `**Verification:**` line is smoke-checked at plan time against the implemented CLI surface (or pre-implementation skeleton). Phantom flags, positional-args invocations against named-flag contracts, and misnamed env vars caught here, not at `/dr-verify` post-`/dr-do`.
- **`/dr-plan` Step 6.5 — AC ↔ V-AC semantic match check** _(TUNE-0155)_ — Validation Checklist rows must verify what the AC actually asserts, not just verbatim mirror the AC number.
- **`/dr-plan` Phase 4 — architectural-superseding probe** _(consumer review)_ — mandatory first sub-step before component breakdown: read archives referenced via `Spawned from` / `Source:` and answer whether the architectural problem is already solved by a sibling task. A 30-second grep at planning time prevents dedicated-host plans for problems already absorbed elsewhere.
- **`skills/evolution/SKILL.md` § Pattern: Split-Architecture Metrics for Absorption Tasks** _(TUNE-0114 follow-up)_ — aggregate token budgets fail when absorption adds on-demand files; replaced with idle hot-path + per-existing-file + on-demand-exempt buckets.
- **`skills/ai-quality/SKILL.md` § Pipeline-Position-Aware AC Formulation** _(consumer review)_ — when AC asserts HTTP status, trace request through full middleware/filter chain; if status is downstream of any validator, phrase as semantic gate, not literal status.
- **`skills/testing/SKILL.md` § Reporting Test Counts in Audit Output** _(consumer review)_ — QA/Compliance MUST derive per-spec test counts via mechanical extractor (framework-neutral contract; per-language regex examples behind `gate:example-only`).
- **`skills/compliance/SKILL.md` Step 7 — stale-base merge-result gate** _(consumer review)_ — before flagging a regression from PR diff vs `origin/<base>`, check whether the diff is a side effect of base advancing past the branch's merge-base; simulate 3-way merge via `git merge-tree` before reporting.
- **`agents/developer.md` — resilience-pattern defaults + design-conformance audit** _(consumer review)_ — circuit-breaker `errorFilter` defaults: 4xx excluded except 408/429 (downstream pressure signals); breaker.close → self-heal observability event with explicit listener-binding enumeration in plan. L3–L4 tasks: post-final-TDD design-conformance audit listing every event/lifecycle binding against the referenced ADR.
- **`templates/prd-template.md` § Success Criteria — falsifiability requirement** _(TUNE-0114 follow-up)_ — every quantitative AC cites verification command + exit-code contract inline. No "presumed met" verdicts.
- **`CLAUDE.md` § Self-Evolution — Validation Discipline** _(TUNE-0114 follow-up)_ — new schema validators ship as standalone `dev-tools/check-*.sh` / `measure-*.sh` scripts, NOT as new branches in `datarim-doctor.sh` (orthogonal-concerns rule).

### Changed

- **`/dr-verify` provider behaviour** _(TUNE-0155)_ — previous «default `deepseek`» literal demoted to chain step #4 (coworker `--profile code` recommended_provider). The CLI flag `--peer-provider` becomes chain step #1 (override). Existing invocations with explicit flag remain compatible; new invocations without the flag now resolve via chain rather than failing.
- **`skills/self-verification/SKILL.md` Findings Schema** _(TUNE-0155)_ — extended with `peer_review_mode` (3-tier enum) and `peer_review_provider_source_layer` (chain-step audit tag). Audit log preserves which external model produced which finding under which dispatch class.
- **Brand-hygiene cleanup** _(TUNE-0150)_ — active runtime cross-references to the external `superpowers:*` skill namespace replaced with local Datarim skill names in `skills/systematic-debugging/SKILL.md` (3 refs) and `skills/finishing-a-development-branch/SKILL.md` (2 refs); `skills/self-verification/SKILL.md` cleaned via TUNE-0155 overwrite (zero `superpowers:` refs remain). External worktree-manager path-interop strings (`~/.config/superpowers/worktrees/`) removed from the cleanup-eligibility list — Datarim runtime owns only `.worktrees/` and `worktrees/`. Lineage from the v2.0.0 absorption is preserved unchanged in CHANGELOG / PRDs / `docs/getting-started.md` (MIT attribution).

### Notes

- Class B-lite additive (no breaking changes). TUNE-0144 inherits scope from PRD-TUNE-0137 v1 → v2 revision; TUNE-0155 extends without contract change. Findings-only mode preserved at all layers — no auto-fix added.
- Cross-Claude-family dispatch (chain step #5) is **first measured tier** — empirical bias delta vs same-model self-critique remains under observation in the active dogfood window.
- Old `dev-tools/measure-verify-cost.sh` remains deprecated side-by-side from v2.0.0 (broken parser shape against current coworker log format); replacement is `dev-tools/measure-invocation-token-cost.sh`.
- Codex CLI degraded mode: when `CODEX_RUNTIME=1` is set, chain step #5 is skipped and step #6 (same-model isolated) is taken; orchestrator MUST propagate the WARN to audit log so operator sees the degraded path.
- Public-surface 4-way sync covered: `data/commands/dr-verify.php` (EN+RU), `docs/commands.md` row, framework `CLAUDE.md` § /dr-verify rewrite, `README.md` mention.
- **Counts-drift correction footnote (TUNE-0163, 2026-05-10)** — `README.md` § Directory Structure previously read `templates/ # Task and document templates (23 templates)`. The `23` figure was incorrect at origin (templates count was 19 at the time of the v2.1.0 sweep — actual `find templates -maxdepth 1 -name '*.md' | wc -l` = 19; templates were never 23). Corrected to `(19 templates)` by TUNE-0163. Original incorrect claim preserved here for audit trail. Same task corrects `(39 skills)` → `(40 skills)` in framework `CLAUDE.md:127` and `pages/about.php:15` on `datarim.club`.

## [2.0.0] — 2026-05-09

**Datarim Evolution V2 — multi-runtime framework (Claude + Codex).** TUNE-0114 umbrella ship.

### Added
- Multi-runtime install — `install.sh` now accepts `--with-claude`, `--with-codex`, `--project DIR`, `--yes`, `--dry-run`, `--force` (no flags = print help; legacy `--copy` still implies Claude with WARN).
- `AGENTS.md` — symlink → `CLAUDE.md` so Codex CLI and other agent runtimes that read `AGENTS.md` by convention work out of the box.
- 14 superpowers skills absorbed: 4 verbatim port (`finishing-a-development-branch`, `receiving-code-review`, `systematic-debugging`, `verification-before-completion`), 8 intent-layer rewrites (`brainstorming`, `dispatching-parallel-agents`, `executing-plans`, `requesting-code-review`, `subagent-driven-development`, `using-git-worktrees`, `writing-plans`, `writing-skills`), 2 merges (`test-driven-development` → `testing.md` § Discipline; `using-superpowers` → `datarim-system.md` § Skill Discovery).
- Per-skill `runtime: [claude, codex]` + `current_aal` / `target_aal` frontmatter on all 38 top-level skills (per AAL Mandate; classification per PRD-TUNE-0114 §7).
- `dev-tools/measure-skill-token-cost.sh` — token-budget regression gate (AC-4 idle hot-path ≤+16% + per-existing-file ≤+30%).
- `dev-tools/check-skill-frontmatter.sh` — AC-8 standalone validator for `runtime:` + AAL keys + AGENTS.md symlink.
- `CHANGELOG.md` — Keep-a-Changelog format introduced.
- `.datarim/baseline-v1.23.0.tokens` — frozen baseline for token-budget verification.

### Changed
- **Honest positioning** — Datarim is now described as **multi-runtime framework (Claude + Codex)**, not "vendor-neutral". Cursor / Goose / Aider — future milestones, not current scope.
- `install.sh` — flag-based architecture; collision handling via atomic `mv -T` backup; `--project DIR` copy mode rejects system paths (`/etc`, `/usr`, `/bin`, `/sbin`, `/System`); `~/.${runtime}/.install.lock` lockfile blocks concurrent runs.
- `skills/datarim-system/SKILL.md` § Skill Discovery — meta-navigation rewrite (merged from `using-superpowers`).
- `skills/testing/SKILL.md` § Discipline — TDD discipline appended (merged from `test-driven-development`); supporting fragment `skills/testing/tdd-discipline.md`.

### Notes
- **Codex disclaimer:** Codex experience may differ — no `Task` / `TodoWrite` primitives. Intent-layer rewrites use functional prose so the absorbed skills work runtime-agnostically.
- **No breaking changes for existing Claude installs.** Refresh via `./install.sh --with-claude` — symlink layout preserved.
- Sub-tasks unblocked: TUNE-0115 (Adversarial Review skill split), TUNE-0117 (Diátaxis reorg), TUNE-0118 (`/dr-status` pull-mode), TUNE-0119 (Party Mode → Consilium-lite).
- Follow-ups spawned: TUNE-0125 (project-local evolution learning routing), TUNE-0116 (Module Manifest — separate task).

## [1.24.0] — 2026-05-07

### Added
- _(TUNE-0109)_ Secure-by-default Network Exposure Gate (tiered model, reusable CI workflow)

## [1.23.0] — 2026-05-04

Baseline reference for TUNE-0114 token-cost regression measurements.
