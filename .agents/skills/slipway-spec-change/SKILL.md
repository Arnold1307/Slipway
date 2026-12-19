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
5. Check links and run `git diff --check`. This repository currently contains no executable deployment platform.

