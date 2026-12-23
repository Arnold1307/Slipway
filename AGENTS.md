# Agent instructions

Read [the engineering guide](docs/engineering-guide.md) and all four specifications before editing Slipway.

- Code lives in `src/slipway/`, tests in `tests/`. The specs describe a wider target; the README section "Grenzen" lists what is missing. Keep it truthful.
- Keep artifact handoff, environment transition, and release requirements traceable to their interfaces.
- Do not add real environment details, deployment credentials, or invented pipeline outcomes.
- Mark approvals, assumptions, and unresolved decisions explicitly.
- Run `pytest`, `python demo/run_demo.py` and `git diff --check`; validate Markdown links.

Use the [Slipway spec-change skill](.agents/skills/slipway-spec-change/SKILL.md) and [read-only reviewer](.agents/agents/slipway-spec-reviewer.md).
