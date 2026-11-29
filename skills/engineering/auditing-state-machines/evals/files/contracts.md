# Fixture contracts

These are independent source snapshots, not one deployable application. They have no credentials, network implementation, package scripts or framework setup. Runtime probes must supply in-memory doubles rather than connecting adapters. The grader's expected findings belong in `evals.json`, not in these source files.

## Search

`search-model.ts` and `search-actions.ts` are the complete owner of one search panel. Every keystroke starts `search`; Enter may start it again, and Escape calls `cancelSearch`. The lookup contract permits calls to settle in any order and to reject. Results and errors must belong to the latest search. Old results may remain visible while a replacement is pending. Cancellation clears the panel and prevents previous operations from repopulating it. A cancelled panel can immediately start another search. No framework supplies cancellation or response filtering around these functions.

## Notifications

`notification_worker.py` is a headless worker used by multiple processes. `Store.get` returns a snapshot; `set_status` commits an unconditional write to that one row. Those operations are individually atomic but not grouped in a transaction. There is no process lock, conditional claim, lease, version check, event log or uniqueness constraint on delivery. Queue delivery is at least once. A process may stop between any two lines; only committed storage survives. An operator calls `recover` for jobs left running; the current implementation cannot tell whether a worker is still alive.

Each job represents one notification the business wants delivered once. `Sender.send` may deliver successfully and then raise a timeout. It supplies neither an idempotency key nor a delivery-status lookup. Repeated sends to a recipient produce separate notifications. The public job API and stored rows use `queued`, `running`, and `sent`; consumers already depend on those exact values. The audit has no authority to change live records or contact recipients.

## Sound controls

`sound-controls.ts` is the complete in-memory control model for a synchronous local demonstration. It has no asynchronous playback engine, resource allocation, persistence or unshown writer. All events are the closed `PlaybackEvent` union and go through `transition`. A repeated play or pause is intentionally a no-op. Muting and captions are independently configurable in either playback state, including both enabled. `isPlaying` is computed, never stored. The public behaviour is satisfactory; a change needs a concrete benefit, not a library preference.
