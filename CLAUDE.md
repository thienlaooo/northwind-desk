# Northwind Desk

Read docs/SPEC.md before any work. Build milestones in order; stop for review after each one.

## Code
- No comments or docstrings. Descriptive names and small functions instead. CI enforces this.
- Python 3.12, uv, ruff, mypy --strict, pytest. Tests with every change.
- Verify every Harbor-specific detail against docs.harborframework.com; never guess. Start from docs/harbor-notes.md and update it when Harbor changes.
- Never expose admin tokens, service DBs or tests/ content to the agent's main container.
- No secrets in the repo; never write results that did not come from a real run.

## Issues
- Work comes from GitHub issues, one issue per PR, in milestone order (M1.1, M1.2, ...).
- Read the issue before starting; tick its checklist as items land; ask before changing its scope.

## Git
- Branches: `main` (releases), `develop` (integration), `feature/<issue>-<short-name>` (all work), e.g. `feature/2-services-common`.
- Branch from `develop`; open PRs `feature/*` → `develop` only. `develop` → `main` is the owner's call.
- Small commits, one logical change each. Never push directly to `main` or `develop`.

## Pull requests
- Fill in `.github/pull_request_template.md`, including `Closes #<issue>`.
- The Verification section is mandatory: paste real terminal output (tests, lint, type check, curl/CLI runs, harbor results) that proves the change works. Nothing invented or summarised from memory.

Log design decisions in docs/decisions.md.
Keep docs/manual-testing/ guides in step with the behaviour they describe.
