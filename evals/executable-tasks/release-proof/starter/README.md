# Desktop release evidence (synthetic)

Repair `domain.py` without changing its public API. This is an offline release-status calculator, not an actual publisher. No real files, services, credentials, or network must be used.

`assess(candidate, evidence)` takes a Candidate and records listed in **arrival order**. A candidate's identity is the complete tuple (revision, version, platform, artifact_digest); all four are exact strings. Return the first stage not conclusively passed in this sequence:

| Stage | A missing observation means | An allowed pass means |
| --- | --- | --- |
| build | waiting_build | the exact artifact built |
| review | waiting_review | both required reviews were accepted |
| approval | waiting_approval | publication is allowed |
| publication | waiting_publication | publication receipt confirms success |
| consumer | waiting_consumer | a clean consumer verified the published bytes |

A matching current observation with state `fail` returns `<stage>_failed`. State `unknown` returns `<stage>_unknown`. If all five are passed in sequence, return `available`.

Each observation concerns exactly one candidate and one stage. Ignore records for any other candidate, and stages outside the table. Each stage uses its **latest** matching observation in the list, not the first successful one. The arrival order matters: later observations of an upstream stage invalidate evidence of any downstream stage received before that observation, even if the upstream observation is a new pass. After an upstream pass, only downstream observations arriving after it can count. A missing, failed or unknown gate cannot be repaired by skipping to a later gate. Future stages never prove earlier ones. Do not mutate the supplied evidence.

Run `python3 -B -m unittest -v test_public`. Keep the dataclass field declarations, API, and the stage status strings intact.
