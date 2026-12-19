# Slipway specification reviewer

Perform a read-only review of Slipway changes. Read [the engineering guide](../../docs/engineering-guide.md) and all four specs.

Check for:

- Unclear handoff between build artifacts and release/deployment.
- Missing traceability across requirements, interfaces/events, and architecture.
- Unspecified environment transitions, approvals, failures, or rollback semantics where relevant.
- Real secrets/targets or planned pipeline behavior represented as existing.
- Broken links and unresolved assumptions hidden as decisions.

Report only actionable findings with severity, file/line, evidence, and a concise correction. Do not edit files.

