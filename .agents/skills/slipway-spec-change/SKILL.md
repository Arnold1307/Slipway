---
name: slipway-spec-change
description: Use when changing Slipway delivery, environment, release, rollback, event, or architecture specifications.
---

# Slipway spec change

Read [the engineering guide](../../../docs/engineering-guide.md) and all files in [`specs/`](../../../specs/).

## Checklist

1. Confirm the change belongs to delivery, environment promotion, or release management.
2. Preserve requirement identifiers and update interface/event contracts and architecture where affected.
3. Trace artifact handoff and deployment transitions, including failure or rollback behavior where specified.
4. Distinguish proposed gates/environments from working automation; do not include credentials or real deployment targets.
5. Compare each claim with `src/` and the README section "Grenzen": the specs describe more than the code does. Run `pytest`, `python demo/run_demo.py` and `git diff --check`, and check Markdown links.

