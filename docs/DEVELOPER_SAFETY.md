# Developer Safety & Secret Hygiene

## Never commit secrets
- `.env` must never be committed.
- If a secret ever lands in git history, rotate it immediately and rewrite history if needed.

## Recommended secret scanning
Pick one of:
- `gitleaks` (simple, popular): run in CI and locally.
- GitHub Advanced Security secret scanning (if available).

Example (gitleaks):
```bash
gitleaks detect --source . --no-git
```

## Local protections
- Use `.env.example` for local dev (safe template).
- Use `.env.docker.example` for Docker/prod-like settings.
- Use `IMS_SKIP_ENV_VALIDATION=1` only as a last resort when debugging.

