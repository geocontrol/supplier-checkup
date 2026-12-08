# Firm Footing (supplier-checkup)

The service rules (retention, audit, sign-in, sessions) and the round-by-round working rules live in the workspace's `CLAUDE.md`, one level up, and in `~/TPM/baseline-design/`. This repo is public: no real charities, suppliers or people, and no secrets.

## Agent skills

### Issue tracker

Issues live in GitHub Issues for geocontrol/supplier-checkup, through the `gh` CLI. They're public. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default labels: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` at the root, created when needed, and `docs/decisions.md` as the decision record instead of ADR files. See `docs/agents/domain.md`.
