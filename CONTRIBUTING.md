# Contributing

## Branch strategy

- Create branches from `main`.
- Feature work goes to branches named `feature/<short-name>`.
- Open Pull Request from `feature/*` to `main`.

## Pull Requests

- Use the PR template in `.github/pull_request_template.md`.
- Keep PR small and reviewable.
- Include verification steps for:
  - check verification flow,
  - web functionality,
  - Telegram bot functionality.

## Quality checks

- CI runs on PRs and `main`.
- Existing quality-gate workflow for fake-detection remains in `.github/workflows/strict-quality-gate.yml`.
