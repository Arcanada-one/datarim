# Governance

Datarim is an open-source project released under the MIT licence (see
[LICENSE](LICENSE)). It is maintained by the Arcanada project.

## Roles

- **Maintainer** — the Arcanada project owner. Sets the roadmap, has the final
  say on scope, releases and security decisions, and appoints or removes code
  owners.
- **Code owners** — designated by the maintainer and listed in
  [`.github/CODEOWNERS`](.github/CODEOWNERS). They review pull requests in
  their areas.
- **Contributors** — anyone who opens an issue, a discussion or a pull request.

## How decisions are made

- **Day-to-day changes:** an issue first for non-trivial work, then a pull
  request against `main` that passes every required CI check. Code owners are
  requested as reviewers automatically. A code-owner approval is not currently
  enforced by branch protection; the maintainer decides whether to enforce it.
- **Larger changes** (lifecycle stages, security gates, breaking changes,
  licence): proposed in an issue, open for comment for at least 7 days, then
  decided by the maintainer with the reasoning recorded in the issue.
- **Disagreements** are resolved on evidence (tests, reproductions, sources) in
  the issue. If that does not settle it, the maintainer decides.

## Releases and security

- Releases are cut by the maintainer or by a code owner the maintainer
  delegates. Release notes are kept in [CHANGELOG.md](CHANGELOG.md).
- Vulnerabilities are reported privately as described in
  [SECURITY.md](SECURITY.md), never in public issues.

## Becoming a code owner

Contributors with a record of accepted, reviewed changes in an area may be
invited by the maintainer to become a code owner for it.

## Changes to this document

Changes to `GOVERNANCE.md` follow the "larger changes" process above.
