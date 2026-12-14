# Dual-mode HMI protocol v0.2

VERIFIED software implementation: ControlAuthority owns one revisioned state. AI, Windows and panel requests use the same configure/admission path. There is no writable safety-override flag. Selecting manual mode cancels acquisition; selecting AI pauses until an explicit resume revalidates the diagnostic step. Every range change cancels the old acquisition and re-enters admission. Unexpected fields, unsupported functions/ranges, stale revisions and altered duplicate requests are rejected.

Windows uses the token-protected localhost POST /control endpoint with bounded JSON, e.g.:

```
{"request_id":"unique-id","expected_revision":12,"action":"MODE","mode":"MANUAL"}
{"request_id":"another-id","expected_revision":13,"action":"SELECT","instrument":"meter","function":"VOLT:DC","range":30}
```

VERIFIED physical-link implementation code (UNVERIFIED on hardware): isolated/commissioned USB 115200 8N1, bounded ASCII lines. The HMI prototype is not the measurement SCPI driver; energy functions remain uncommissioned. Existing measurement protocol limits are not enlarged by the HMI's larger display-state frame.

```
HMI:HELLO ABCD1234
HMI:EVT {"boot":"ABCD1234","seq":1,"revision":13,"kind":"NAV","delta":1}
HMI:EVT {"boot":"ABCD1234","seq":2,"revision":13,"kind":"ADJUST","delta":-1}
HMI:EVT {"boot":"ABCD1234","seq":3,"revision":13,"kind":"APPLY"}
HMI:STATE {"boot":"ABCD1234","host":"host-session-id","frame":1,"revision":14,"lines":["MANUAL meter","VOLT:DC","30.0","21.0018 V","MANUAL_MEASURING","FUNCTION:VOLT:DC"]}
HMI:ACK 1
```

Encoder 1 rotation moves the field cursor; its push button moves to the next field. Encoder 2 rotation edits the selected MODE, INSTRUMENT, FUNCTION or RANGE field; its push applies. Drafts are marked `?` and do not configure hardware. Apply uses the revision from the displayed state/edit start. A newer Windows/panel/AI setting invalidates a stale draft. Replayed event sequences are ignored. Host states contain boot identity, host session, monotonically increasing frame and control revision; the firmware rejects stale frames and acknowledges after issuing all OLED chunks. ACK does not optically verify the display.

The Windows dropdowns follow accepted state unless the technician is editing an explicitly unapplied draft; Apply then uses the draft's original revision. The OLED shows acknowledged selection, range, reading, phase and draft/rejection. Offline mode does not grant local control. Both modes currently require the PC, consistent with the host-owned diagnostic logic. The HMI's 1 s display-offline timer does not replace or relax the independent 500 ms energy lease target.

BLOCKED physical operation: firmware compilation, exact dependency pinning, board fit/routing and hardware testing remain open. The SerialPanelWorker requires an explicitly commissioned link and exact USB identity; the supplied example config is disabled. The control-side interface never carries DUT, relay, source/load permission or STOP wiring. A real instrument adapter must supply the independent guard check plus qualified isolation/range switching; absent qualification denies both manual and AI switching.
