# Release checklist

Current candidate: 3.7.0 RC13.

## Before approval

- [x] Run offline regression tests for session routing, cost estimates, date boundaries,
  credential fallback, verified updates, context settings, and budget reservations.
- [x] Generate English and French interfaces and check both JavaScript bundles.
- [x] Build the Windows executable.
- [ ] Run the RC13 packaged self-test in an isolated environment.
- [x] Run the isolated browser UI fixture: context settings, budget controls, draft isolation, recovery menu and blocked status.
- [x] Test debounced window lifecycle, close preferences, custom usage calendar and currency formatting.
- [ ] Verify the actual Windows notification area icon, notification display, open and exit actions.
- [ ] Manually exercise the packaged interface in English and French on a clean Windows profile.
- [ ] Validate an authorized API session, including native context diagnostics and compaction.
- [x] Simulate budget exhaustion, successful queue delivery, and interrupted transport with the worker protocol and durable recovery storage.
- [ ] Validate a controlled budget stop and an interrupted tool execution against the actual Claude process.
- [x] Simulate 20 simultaneous budget reservations and verify the safety reserve is not overcommitted.
- [x] Measure a native Windows process tree and verify unrelated process exclusion.
- [x] Verify single-instance state locking, encrypted rendezvous and refusal to shut down active work.
- [ ] Check simultaneous sessions and inter-session return reports under realistic workload.
- [ ] Verify credential persistence and update on a clean Windows installation.
- [x] Run all 156 Python regression tests, including session replay, security, branching and rewind.
- [ ] Validate file rewind, session branching and export in a real project with explicit user approval.
- [ ] Obtain maintainer approval before publishing a stable release.
- [ ] Publish the approved executable, checksum, release notes, and matching source tag.

The rolling spending cap is a local estimate. The safety reserve reduces the effective
cap; it cannot represent the actual Anthropic account balance or guarantee that an
already in-flight model request will stay below the cap. No task is automatically
replayed on a different API key after execution has begun.
