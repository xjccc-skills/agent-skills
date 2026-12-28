# Role selection

Use available roles or project equivalents: `feature-architect` for contracts,
`backend-builder` for services, `frontend-builder` for web, `client-builder`
for native targets, `ui-reviewer` for visible states, `qa-verifier` for
acceptance and `code-reviewer` for the integrated diff.

## A handoff that exposes compensating errors

For a reversible conversion from meters to millimeters, give the sender and
reader separate files. The coordinator checks three observations on the same
candidate.

| Observation | Input | Required result |
| --- | --- | --- |
| Actual sender output | 2 meters | integer field `mm` equal to 2000 |
| Reader with a contract fixture | `{"mm":2000}` | 2 meters |
| Connected path | 2 meters | 2 meters |

If both ends skip conversion, the connected result looks correct while the
first two checks fail. Share the observed fields alongside the contract fixture.
Redact sensitive data first.
Keep a passing endpoint unchanged when repairing its peer. For lossy mappings
use the specified rounding or tolerance at each boundary.

## Retrying a handoff

Keep the last tested combination separate from each writer's proposed
changes. Record the contract, the observed message and the input that
produced it. Test both a known-good fixture and the real sender output.
A successful round trip can hide offsetting errors.

- When one endpoint is correct and the connected path still fails, keep
  its file and give the other owner the observed mismatch.
- When each endpoint passes but the joined path fails, inspect the shared
  boundary and identify the first divergence before assigning edits.
- If the joined candidate breaks previously working cases, retain the
  previous combination. Keep the staged evidence so the next attempt can
  address the conflict. Recheck all affected contracts after integration.

Keep a passing endpoint's isolated proposal across a joint rollback. To
reuse it, confirm the owner, contract, permitted paths, inputs, versions
and dependencies still match. Restage it on a clean copy of the retained
baseline. Rerun its independent checks and capture the actual payload
before handing it to the other owner. Reopen the first endpoint if a check
fails or its assumptions change. Always test the new combination before
promoting it. A staged proposal is never proof that the pair works.
