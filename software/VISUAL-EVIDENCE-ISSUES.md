# Visual evidence regression records

All failures below were reproduced by a deterministic regression before correction. Tests use synthetic streams and do not qualify hardware. Run `node software/visual/test_evidence.cjs`.

| Permanent ID | Root cause and correction | Regression |
|---|---|---|
| GP-VIS-001 | Enumeration completed after Close and relabeled the panel live. Generation checks now reject the stale completion. | late enumeration cannot relabel a closed camera live |
| GP-VIS-002 | Asynchronous still encoding continued to download after Close. Capture cancellation and generation checks now guard each awaited stage. | closing while a still encodes cancels its exports |
| GP-VIS-003 | The byte cap stopped recording but exported accumulated chunks as a partial clip. Overflow now discards the whole clip. | oversized recording never exports a misleading partial clip |
| GP-VIS-004 | A second Stop finalized an inactive recorder before its queued final data event. An idempotent stop request now waits for onstop. | double Stop waits for the final recorder data event |
| GP-VIS-005 | Default stop reason incorrectly attributed an unsolicited recorder stop to the user. The default is now RECORDER_STOP; the button explicitly sets USER_STOP. | an unsolicited recorder stop is not attributed to the user |
| GP-VIS-006 | A canceled recorder awaiting a delayed stop event held the recording slot after reopening. Close releases that slot, and identity checks prevent old callbacks clearing a new job. | late stop event cannot block or clear a reopened recording |

MediaRecorder queues its final data event before stop completion; see [MediaRecorder.stop](https://developer.mozilla.org/en-US/docs/Web/API/MediaRecorder/stop). Programmatic track cleanup also handles its own UI state; see [MediaStreamTrack.stop](https://developer.mozilla.org/en-US/docs/Web/API/MediaStreamTrack/stop).
