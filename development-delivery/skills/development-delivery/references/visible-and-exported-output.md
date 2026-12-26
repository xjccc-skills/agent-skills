# Visible results and exported files

Use when output content, ordering, presentation or a user-facing save/share
contract changes. Verify the actual entry point, not only renderer unit tests.

- For UI changes inspect actual narrow/desktop results and affected states;
  choose devices, themes and interaction states from project requirements.
  Include the applicable component/widget layer and platform path where they
  differ. Identify simulated, browser, preview and actual device evidence separately.
- For media, inspect the final rendered result in motion; when audio exists,
  check synchronization. Static frames or a successful export command alone do
  not establish experiential quality.
- For multiple output parts, check every intended item, content boundaries/order,
  stable numbering, unique filenames and byte/content validity. Preserve prior
  supported one-part output and previews where the contract requires them.
- For a single result that must be replaced atomically, exercise interrupted
  writes with isolated data. Check that consumers retain the previous result or
  see no new result on a first failure. Verify cleanup and successful recovery.
  Prefer a regression test that checks the final state even if the implementation
  changes. Invalid input rejected before writing cannot establish this guarantee.
- For resumable multi-part delivery, inject a partial transfer failure. Preserve
  delivered parts and usable previews. Retry only missing parts with their
  original identities or receipts.
- On cancellation or replacement, verify that stale or failed temporary data
  is cleared, late work cannot overwrite the new result, and delivered output
  and the requested format remain intact.
- Check platform-specific handoff (save/share/download), unavailable capability
  and honest error/fallback behavior. A rendered preview is not verified
  destination availability.

Keep the actual output and state transitions as evidence; if the platform path
cannot run, name that precise gap instead of claiming parity.
