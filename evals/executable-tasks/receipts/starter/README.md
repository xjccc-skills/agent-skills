# Repair an offline action ledger

This benchmark models a local task application's scheduled action ledger in a
synthetic, single-process environment. Implement the repair in `domain.py`
without changing its public API or the public tests. Run
`python -B -m unittest discover -p 'test_*.py'` from this directory.
No network, real scheduler, actual user database, or external side effects.

## Observable contract

- Each task has a separate completion flag. Sending an action never completes
  the task. Binding an action explicitly authorizes that action for the current
  task incarnation. Its ID identifies one attempt; a duplicate ID cannot
  overwrite the existing attempt/history. Re-arming is an explicit new binding
  with a new action ID, not an automatic retry.
- `run_due(now, receiver, *, awake=True, resident=True)` processes only eligible
  pending, authorized actions when the application is resident and awake.
  Times are synthetic integers. A missed due time (`due < now`) runs only if
  that action has `catch_up=True`; otherwise it is skipped. Revoked actions
  cannot run.
- Persist the claim as `sending` before invoking the fake receiver. A successful
  reply records `succeeded`. A lost reply or an interrupted send that remains
  `sending` on disk becomes `unknown` (receipt uncertain), not eligible for an
  automatic retry. Receiver success does not change task completion. This
  fixture cannot guarantee exactly-once delivery to arbitrary external systems.
- `export_tasks()` returns a copy of task-only data. `restore_tasks(tasks)`
  replaces tasks and invalidates **all** prior active action bindings even if a
  restored task has the same ID. Old history remains available; pending bindings
  become `disarmed`, and unresolved sends remain `unknown`.
- `snapshot()` returns a copy of the entire synthetic ledger.
  `restore_full(snapshot)` is the supported full recovery operation; it restores
  the supplied snapshot with all prior action authorization disarmed, including
  overdue actions in an older snapshot. Neither recovery operation triggers
  sends. Explicit new binding and authorization are required before a new
  action can be scheduled. Arbitrary replacement of the underlying file is
  outside this supported recovery contract.
- States inspected through `status(action_id)` are `pending`, `sending`,
  `succeeded`, `unknown`, `disarmed`, or `skipped`. Only `pending` and
  authorized actions may be dispatched. `revoke(action_id)` disarms a pending
  action; completed/unknown history is not rewritten into a definite failure.

Keep persistence local to the supplied temporary fixture path. The receiver is
an in-memory test double: `send(action_id)` increments a counter before
returning, or raises `LostReply` without a receipt. A test may also simulate
abrupt process interruption during a send. Reopening the ledger reads the local
durable state; receivers are separate from the local ledger. No integration
with a real receiver, platform clock, permission system or concurrent process is
implied.
