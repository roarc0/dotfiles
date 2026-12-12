# Working on this repository

The objective is to collect reproducible settings, configuration, and scripts
that keep Linux/Unix machines well organized, secure, and performant, with
services exposed clearly, securely, and reliably.

- Keep complexity down. Prefer the smallest complete solution, existing patterns,
  and standard tools. Avoid unnecessary abstractions, dependencies, options, and
  speculative features; remove redundant code when it is safe to do so.
- Keep things organized: use focused functions, clear names, and the repository's
  existing directory structure. Keep related configuration, setup scripts, tests,
  and documentation easy to find, and avoid unrelated changes in the same task.
- Keep one canonical path per script or configuration. Do not add symlinks or
  compatibility aliases inside the repository; update callers when moving files.
  Installer-created links in the user's home are a separate deployment choice.
- Keep every intentional change reproducible from this repository. Track the
  source configuration, setup or repair commands, relevant tests, and concise
  reapply instructions. A live-machine change is not complete until its durable
  equivalent is in the repo.
- Prefer repeatable setup scripts that detect existing state, preserve unrelated
  settings, and back up files before replacing host configuration. Document any
  required privileges, manual steps, and checks that cannot be automated.
- Never commit passwords, tokens, encryption keys, private keys, or sensitive
  runtime backups. Document how to supply secrets locally instead.
- Agents may refine this file with verified, durable lessons for future sessions.
  Keep the guidance generic and concise; examples should clarify a principle.
  Replace stale or redundant advice instead of accumulating rules. Put specific
  setup details in documentation, and regression cases in tests, not here.
- Preserve existing behavior and user constraints. Ask before behavior changes
  outside the authorized scope; editing this file does not expand that authority.
- Separate diagnostics from repairs. Report evidence accurately, distinguish
  expected states from failures, and never claim an unverified repair succeeded.
- Validate changes with relevant tests and live read-only checks when possible.
  State what remains unverified. Do not disrupt running services just to test
  them without authorization.
- Respect macOS and Linux distro differences. Keep shared helpers portable to
  their supported shells and make platform-specific dependencies explicit.
- Commit completed changes when requested, verify that no secrets are staged,
  and report the commit. Do not push without authorization.
