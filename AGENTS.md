# Working on this environment

- Keep complexity down. Prefer the smallest complete solution, existing patterns,
  and standard tools. Avoid unnecessary abstractions, dependencies, options, and
  speculative features; remove redundant code when it is safe to do so.
- Keep things organized: use focused functions, clear names, and the repository's
  existing directory structure. Keep related configuration, setup scripts, tests,
  and documentation easy to find, and avoid unrelated changes in the same task.
- Keep every intentional change reproducible from this repository. Track the
  source configuration, setup or repair commands, relevant tests, and concise
  reapply instructions. A live-machine change is not complete until its durable
  equivalent is in the repo.
- Prefer repeatable setup scripts that detect existing state, preserve unrelated
  settings, and back up files before replacing host configuration. Document any
  required privileges, manual steps, and checks that cannot be automated.
- Never commit passwords, tokens, encryption keys, private keys, or sensitive
  runtime backups. Document how to supply secrets locally instead.
- Self-improvement includes editing this file: carry forward verified, durable
  lessons about how to evolve this repo so future sessions avoid repeated mistakes.
  Refine or replace existing guidance first; remove stale or redundant advice.
  Keep only actionable, repo-relevant lessons, not session logs, temporary status,
  speculative rules, or details better kept in code, tests, or documentation.
  Preserve user constraints; this permission does not expand system-change authority.
- Preserve existing behavior and SSD-write reduction settings unless the user
  authorizes a change. Ask before changing tuning, logging, mount/unlock behavior,
  update policy, or security policy when that change is not already authorized.
- Keep checks in focused functions. Separate diagnostics from repairs, distinguish
  intentionally stopped or manually mounted resources from failures, and never
  report an unverified repair as successful.
- Validate changes with relevant tests and live read-only checks when possible.
  State what remains unverified, particularly reboot and unlock behavior. Do not
  disrupt running services just to test them without authorization.
- Commit completed changes when requested, verify that no secrets are staged,
  and report the commit. Do not push without authorization.
