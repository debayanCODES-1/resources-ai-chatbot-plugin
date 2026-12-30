# Restart and duplicate reply experiment

Local model for [Jenkins chatbot #724](https://github.com/jenkinsci/resources-ai-chatbot-plugin/issues/724). Run `python test_recovery.py` with Python 3.12 and the standard library.

## Proposed transition ownership

The controller checks permissions on each request and serializes replies against the paused revision. One reply may advance a paused run. Before handing a read to the worker the controller records a dispatch event. The worker returns a step ID and revision. Only the controller can accept that result and advance the checkpoint. Cancellation advances the revision so a stale result cannot revive a cancelled step.

If a result is durable but the checkpoint is missing, replay advances the checkpoint without another call. A dispatch marker without a result cannot establish whether the call happened. Surface an unknown outcome instead of retrying. Any build scheduling or reconciliation belongs to #614. A revoked permission, expired reference or unknown schema blocks reuse.

## Limits

SQLite stands in for a durable journal. This is not a storage proposal. Event names are provisional pending #611. The test models a single paused step with two concurrent connections. It reopens the database across transitions and simulates interruption by omitting the next transition. It does not kill processes or exercise Jenkins permissions, FastAPI, or a real scheduler. The mock tool records only its invocation. No build logs or credentials are stored.

Codex assisted with this experiment and local verification.
