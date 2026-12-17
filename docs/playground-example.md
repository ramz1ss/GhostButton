# GhostButton Playground — example audit

This is an illustrative report, derived from the independently maintained
[fixture expectations](../playground/expectations.json). It is **not** a claim
that a particular CI run passed. Download the actual `playground-audit-<os>`
artifact from a [Browser tests run](https://github.com/ramz1ss/GhostButton/actions/workflows/test.yml)
for measured results, including before/after JPEGs embedded in the JSON.

| Fixture | Intended observation | Example audit status | Example actual evidence | Suggested investigation |
| --- | --- | --- | --- | --- |
| Dead button | No side effect | Inconclusive | No visible or network response | Verify handler and delayed effects |
| Client-side update | Details appear | Pass | UI text changes; no requests | No request is necessary |
| Successful API | HTTP 200 | Pass | GET success endpoint, 200 | Verify the business result |
| Failed API | HTTP 503 | Fail | GET failure endpoint, 503 | Inspect service availability |
| Working modal | Dialog opens | Pass | Visible UI change, no requests | Verify accessibility and close behavior |
| Broken link | HTTP 404 | Fail | HEAD destination, 404 | Confirm GET, repair route |
| Failed form | HTTP 422 | Fail | GET form endpoint, 422 | Review validation and error handling |
| Runtime error | Uncaught exception | Fail | Runtime error: Playground calculation failed | Fix event handler |
| Persistent loading | Busy after deadline | Inconclusive | aria-busy remains true | Test timeouts and cleanup |
| Placeholder | Unfinished copy | Inconclusive | Lorem ipsum text | Confirm and replace |
| Layout (desktop) | Fits 1440 px | Pass | Document fits viewport | None for this check |
| Layout (mobile) | Exceeds 390 px | Fail | Document wider than viewport | Remove fixed width or constrain it |

Each measured observation contains the viewport, selector, generic expected
behavior, detected behavior, status, classification, recommendation, relevant
network requests, console/runtime errors, and references into the `visuals`
map. Interaction screenshots include before and after views. A missing screenshot
is reported as unavailable rather than fabricated. Link checks use HEAD on desktop;
both viewport scans exercise the interaction fixtures and document overflow.

The fixture intentionally has failures: an audit score below 100 is expected.
Regression success means matching the oracle, not a defect-free fixture.
