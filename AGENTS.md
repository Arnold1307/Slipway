# Agent instructions

Read [the engineering guide](docs/engineering-guide.md) and all four specifications before editing Slipway.

- Code lives in `src/slipway/`, tests in `tests/`. The specs describe a wider target; the README section "Grenzen" lists what is missing. Keep it truthful.
- Keep artifact handoff, environment transition, and release requirements traceable to their interfaces.
- Do not add real environment details, deployment credentials, or invented pipeline outcomes.
- Mark approvals, assumptions, and unresolved decisions explicitly.
- Run `pytest`, `python demo/run_demo.py` and `git diff --check`; validate Markdown links.

Use the [Slipway spec-change skill](.agents/skills/slipway-spec-change/SKILL.md) and [read-only reviewer](.agents/agents/slipway-spec-reviewer.md).

## Agents and skills for this code

Read the matching file before you start; Claude Code loads them by itself.

| File | Use for |
|---|---|
| [`slipway-freigaberegel`](.claude/skills/slipway-freigaberegel/SKILL.md) | Skill: Freigaberegel in Slipway ergänzen oder ändern |
| [`slipway-migration-check`](.claude/skills/slipway-migration-check/SKILL.md) | Skill: SQL-Migrationen auf Rollback-Tauglichkeit prüfen oder die Regeln dafür ändern |
| [`slipway-deploy`](.claude/skills/slipway-deploy/SKILL.md) | Skill: Deploy, Rollback oder Umgebungsdatei in Slipway ändern |
| [`slipway-release-reviewer`](.claude/agents/slipway-release-reviewer.md) | Agent: Prüft Slipway-Änderungen darauf, ob ein Release ohne gültigen Beleg ausgerollt werden kann oder ein Rollback bricht |
