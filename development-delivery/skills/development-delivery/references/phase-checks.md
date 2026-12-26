# Checks beyond a local edit

- Readiness: assess each target before the whole. Unpublished can be ready.
  Readiness grants no release authority.
- Authorized release: verify target, version, compatibility and recovery
  first. Check distribution with a clean consumer. Report build, merge,
  deployment, availability and acceptance separately.
- Incident: trace one safe ID, time and version through failure and recovery.
  Distinguish cause from current health.

## Durable writes

For durable writes interrupt synthetic data mid-write with and without prior
data. Check reader visibility during and after failure, propagation, cleanup,
cancellation and retry. Disclose substitute limits. Never weaken checks or
extend timeouts to claim success.
