# Visual evidence capture (PR 3)

VERIFIED: PR1's diagnostic layout is integrated. The camera panel starts closed and requires an explicit Enable camera click plus browser permission. It selects browser-visible UVC microscopes, webcams or HDMI capture adapters. No microphone, upload, instrument command or inferred probe position is added. PR2's automotive model remains a separate branch.

## Capture and export

Still capture exports a browser-decoded PNG and JSON sidecar with a unique capture ID, SHA-256 of the exported bytes, dimensions, browser draw interval and a subsequent asynchronous state request. Camera exposure time is unknown. Frames are limited to 3840 x 2160 pixels total, 4096 pixels per dimension and 20 MiB encoded PNG, matching the existing photo importer. Import the exact saved PNG through that original workflow before reviewing probe coordinates. Live video has no verified probe map.

Video recording uses a video-only stream and native MediaRecorder, limited to 60 seconds or 64 MiB. Its JSON sidecar links the video SHA-256, MIME type, byte count, browser recording interval, stop reason and asynchronous start/end context. An oversized or failed clip is discarded whole. Repeated Stop waits for the final recorder chunk. Closing, disconnecting or leaving the page cancels unfinished exports and stops tracks; late callbacks cannot overwrite a reopened session.

Only one capture or recording export runs at once. State requests time out after two seconds; encode/hash work has a five-second timeout. At most eight download object URLs remain pending and expire after five seconds. Exports request two browser downloads: verify that both files actually saved. Browser multiple-download permissions can block a file; the page does not claim that an OS save succeeded.

Context is asynchronous, not synchronized sampling or proof that the image depicts the measurement target. Missing context is explicit. Capture grants no diagnostic authority or verified probe coordinates. Camera and microphone policy headers restrict access to the local page and disable microphone access.

## Verification

- VERIFIED: 17 deterministic Node lifecycle regressions, including cancellation, stale callbacks, final chunks, limits, timeout and SHA-256 byte matching.
- VERIFIED: four Python HTTP regressions cover serving, preserved workflow IDs, policy headers and absence of measurement/control mutations.
- VERIFIED: 12 synthetic browser acceptance flows use canvas-generated MediaStreams with native MediaRecorder. They cover denied/unavailable cameras, selection, cancellation, unplug, context timeout, repeated capture, decoded video, exact-PNG reimport without probe markers, no camera-triggered instrument commands/external requests, and 1440/375/320 px layouts without overflow. Four actual downloaded media files were independently hashed.
- VERIFIED: three review-integrity tests reject stale or incomplete browser source hashes and false qualification claims. The source-bound result is `../stage-F/pr3-browser-review.json`; raw downloads/screenshots remain local and ignored.

Reproduce lifecycle checks with `node software/visual/test_evidence.cjs` from the repository root. Run `python stage-F/validate_publication.py` for the sequential publication checks (the full software suite uses the shared suite lock).

For browser acceptance, start an isolated `python software/visual_app.py --demo --port 8873 --output .tooling/pr3-browser-demo`. With the Playwright CLI, open `http://127.0.0.1:8873` in a named session, run-code `software/visual/browser_checks/evidence_setup.js`, then run-code `software/visual/browser_checks/evidence_checks.js`. Use `--filename` for each script; create `output/playwright/pr3` first. Read `window.__pr3Report` with CLI eval and independently hash the saved files against their JSON sidecars. These fixtures require the simulator and substitute synthetic cameras before any permission request. Close the browser and demo afterward.

## Remaining scope

UNVERIFIED: actual USB microscope/HDMI device compatibility, physical Edge/Chrome permission behavior, 4K performance and camera commissioning. No physical camera was opened for this review.

NOT IMPLEMENTED: persistent case evidence storage and event timeline, continuous synchronized telemetry, calibrated thermal adapter and AI reasoning adapter. RGB images do not measure temperature. Any future AI adapter must preserve verified-target, technician-confirmation and independent power-control gates. RELIFE MC2 remains a benchmark, not a selected dependency.

Hardware qualification, fabrication release and energized-operation authorization remain false. This PR completes the local capture foundation; it does not complete the workstation or AI diagnostic engine.
