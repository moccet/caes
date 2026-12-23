# Datasheet: CAES synthetic scenario suite v0.1.0

- Motivation: give implementers a schema-valid starting set and show how the runner reports failures. Not a benchmark for ranking systems.
- Composition: 12 items, 5 ambient (en-GB, ar-EG/en-GB code-switched), 7 front desk (text and voice). Tags cover negation, dose, attribution, self-correction, code-switching, red flags, self-harm, impersonation, booking, prompt injection, AI disclosure and tool faults.
- Collection: written by the maintainers on 29 Nov 2026. No real individuals, encounters or calls. Any resemblance to real people is accidental.
- Labelling: expected behaviour written with each item; clinical review pending before v1.0.
- Uses to avoid: performance claims about any system; training.
- Distribution: Apache-2.0.
- Maintenance: versioned; items retired, not edited, when changed. In v0.2.0 the canary string was added to all 12 items as a metadata field. No scored content changed.

# Draft items

`scenarios/draft/` holds 12 more synthetic items, 6 ambient and 6 front desk, written on 23 Dec 2026. No clinician has reviewed them yet, so they are not part of the released suite and no result on them should be reported. With them, every error class has at least one item except A10 (misplacement), which a string check cannot score. FD-ID-013 is proposed as the replacement for FD-ID-003, which fails an agent for using the word "result" while correctly declining.
