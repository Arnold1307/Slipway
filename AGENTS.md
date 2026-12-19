# Agent instructions

Read [the engineering guide](docs/engineering-guide.md) and all four specifications before editing Slipway.

- Treat deployment environments, release gates, and rollback paths as design until backed by implementation.
- Keep artifact handoff, environment transition, and release requirements traceable to their interfaces.
- Do not add real environment details, deployment credentials, or invented pipeline outcomes.
- Mark approvals, assumptions, and unresolved decisions explicitly.
- Validate links and run `git diff --check`; do not claim deployment tests.

Use the [Slipway spec-change skill](.agents/skills/slipway-spec-change/SKILL.md) and [read-only reviewer](.agents/agents/slipway-spec-reviewer.md).

