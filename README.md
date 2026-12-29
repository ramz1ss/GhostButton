<div align="center">

<img src="docs/banner.svg" alt="GhostButton — AI builds it. We check if it works." width="100%">

[![Browser tests](https://github.com/ramz1ss/GhostButton/actions/workflows/test.yml/badge.svg)](https://github.com/ramz1ss/GhostButton/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-a88aff)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB)
![Status](https://img.shields.io/badge/status-early%20preview-orange)
[![Version 0.2.0](https://img.shields.io/badge/version-0.2.0-a88aff)](CHANGELOG.md)

[![Grok Build plugin](https://img.shields.io/badge/Grok_Build-plugin-9871ff)](#grok-build-plugin)
[![Commands](https://img.shields.io/badge/commands-4-9871ff)](commands)
[![Playground scenarios](https://img.shields.io/badge/playground-11_scenarios-9871ff)](playground/expectations.json)

**Your website looks finished. Is it?**

[Quick start](#quick-start) · [Features](#what-ghostbutton-checks) · [Playground](#ghostbutton-playground) · [CLI](#command-line) · [Roadmap](#roadmap) · [Contribute](CONTRIBUTING.md)

</div>

GhostButton is a local-first, open-source reality check for websites. It opens an authorized web app in a real Chromium browser, gathers evidence of observable failures and flags suspicious unfinished UI. Built for AI-assisted developers, indie hackers, founders and QA teams. No API key. No account. No subscription.

## Grok Build plugin

<img src="assets/ghostbutton.png" width="88" align="right" alt="GhostButton plugin logo">

**Did the fix work, or did the test stop seeing the button?** Compare two reports from the same page. GhostButton keeps missing observations separate from passing checks.

| Command | What you get |
| --- | --- |
| `/ghost-scan` | A desktop and mobile check of a disposable local test page. Passive by default. |
| `/ghost-playground` | A local practice run with intentionally broken and working controls. |
| `/ghost-report` | A summary of one local JSON report, including inconclusive observations. |
| `/ghost-diff` | New failures, newly passing observations and gaps in coverage between two reports. |

This repository contains the [plugin manifest](.cursor-plugin/plugin.json) and [skill](skills/ghostbutton/SKILL.md). Load the repository in a compatible plugin client. Check its command list for namespace prefixes. Installing the Python scanner alone does not register plugin commands.

**Try it without a browser.** Open this repository with the plugin enabled and ask:

> Use /ghost-diff to compare docs/plugin-examples/before.json with docs/plugin-examples/after.json. What failed, and what stopped being observed?

The synthetic example has one new desktop failure and one missing mobile observation. Reproduce the comparison with Python 3.10+ from the repository root:

```bash
python -I skills/ghostbutton/scripts/review.py docs/plugin-examples/before.json docs/plugin-examples/after.json
```

Report review uses only the Python standard library. Supply regular JSON files up to 32 MiB each. Comparison matches observations by viewport, kind and selector, or by viewport for page layout. Compare the same URL, probe setting and link budget. Changed selectors, background requests and missing coverage require human review. Row numbers start at 1. Exit 0 indicates successful analysis even if failures were found. Exit 2 indicates invalid input or an unavailable scan.

For browser commands, follow [Quick start](#quick-start) first. Run the client with access to that virtual environment. The plugin uses the installed scanner on loopback test pages. Scanned pages may load external assets. Keep reports and screenshots private. The report helper omits URLs, labels, screenshots and request logs from its output. No API key, telemetry, MCP server or automatic hook is added. Client integration testing is pending.

## What's new in v0.2.0 — GhostButton Playground

> **Don't just trust the detector. Test it yourself.** The new dedicated Playground is an independent, reproducible fixture lab for validating GhostButton's accuracy.

| New capability | What's improved |
| --- | --- |
| **11 test scenarios** | Dead buttons, working UI, success/failure requests, modals, broken links, forms, runtime errors, loading, placeholders and responsive overflow. |
| **Intelligent detection** | Client-side interactions without network requests can pass. Unresponsive or ambiguous interactions are marked inconclusive. |
| **Evidence-first reports** | Expected vs. actual behavior, screenshots, network activity, console errors and actionable recommendations. |
| **Automated verification** | Desktop and mobile regression coverage; 12 tests passed on Ubuntu, Windows and macOS in the verified v0.2.0 workflow. |

**[Explore the Playground ↓](#ghostbutton-playground)** · [Example audit report](docs/playground-example.md) · [Verified CI run & audit artifacts](https://github.com/ramz1ss/GhostButton/actions/runs/50041441670) · [Full changelog](CHANGELOG.md)

Built in response to community feedback on X. Thank you for helping make GhostButton more trustworthy.

![Illustrative GhostButton dashboard](docs/dashboard.svg)

*Illustration of the dashboard and example findings, not a live scan or test result.*

## What GhostButton checks

| Check | Evidence |
| --- | --- |
| Ghost controls | Placeholder links and optional probes of explicitly marked safe buttons |
| Network failures | HTTP errors and failed browser requests |
| Runtime errors | Uncaught JavaScript exceptions |
| Broken links | Bounded same-origin HEAD requests |
| Unfinished content | Common placeholder text |
| Mobile layout | Horizontal overflow at an emulated 390px viewport |
| Control labels | Missing obvious labels (not a full accessibility audit) |
| Visual evidence | Browser screenshot, JSON report, coding-agent fix brief |

## Quick start

Requires Python 3.10+.

```bash
git clone https://github.com/ramz1ss/GhostButton.git
cd GhostButton
python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install .
python -m playwright install chromium
python -m ghostbutton serve
```

Open **http://127.0.0.1:8765**. Select **Audit Playground** to scan the dedicated fixture, or **Try the deliberately broken demo** for the original test site. Or enter a URL you own or have permission to test.

On Linux, install missing browser dependencies using `python -m playwright install --with-deps chromium`. Set `GHOSTBUTTON_CHROMIUM` if you need to override the Chromium executable.

## Command line

```bash
python -m ghostbutton scan http://localhost:3000 --authorized --json report.json --screenshot capture.png
python -m ghostbutton scan http://localhost:3000 --authorized --fail-on error
```

Exit status: 0 = completed within threshold; 1 = threshold exceeded; 2 = failed or unavailable. `--max-links 0` disables HEAD checks. `--fail-on warning` fails on warnings and errors. Review findings alone do not fail CI.

### Opt-in button probing

In a disposable test app, mark known harmless buttons:

```html
<button data-ghost-safe="true">Show details</button>
```

Enable `--probe` or the dashboard checkbox. GhostButton compares visible text, control state, URL, scroll, dialogs, popups, runtime exceptions and relevant network activity during a 1.2-second observation window, on desktop and mobile. A client-side change without a request is a valid observed response. An unresponsive control or persistent loading state is **inconclusive**, not proof of a defect. Unmarked controls are excluded; forms require explicit opt-in on both the button and its GET form. Non-read requests are still blocked, and blocked writes are not classified as server failures.

## GhostButton Playground

A dedicated, deterministic fixture lab for evaluating the detector independently.
Launch the existing local dashboard and visit **http://127.0.0.1:8765/playground**.
Try any scenario manually; reload to reset. Select **Audit Playground** in the
dashboard for a real report, or run this in another terminal:

```bash
python -m ghostbutton scan http://127.0.0.1:8765/playground --authorized --probe --json report.json --screenshot capture.png
```

The JSON includes per-observation expected and actual behavior, pass/fail/inconclusive
status, classification, network activity, console/runtime errors, before/after
evidence (embedded JPEGs), and actionable recommendations. Reports can contain
sensitive data; review them before sharing.

| Scenario | Expected detector result |
| --- | --- |
| Dead button | Inconclusive — unresponsive |
| Client-side UI update | Pass — client-side |
| API returns 200 | Pass — network success |
| API returns 503 | Fail — network failure |
| Modal opens | Pass — client-side |
| Broken link | Fail — HEAD returns 404 |
| Failed GET form | Fail — HTTP 422 |
| Uncaught JavaScript exception | Fail — runtime error |
| Infinite loading | Inconclusive — loading pending |
| Placeholder copy | Inconclusive — placeholder |
| Mobile horizontal overflow | Fail on mobile; pass on desktop |

The [independent fixture oracle](playground/expectations.json) is used by regression
tests, not by the scanner. See the [example audit](docs/playground-example.md)
and actual per-OS audit artifacts from [GitHub Actions](https://github.com/ramz1ss/GhostButton/actions/workflows/test.yml).
A fixture audit can contain deliberate failures while the regression suite passes.
Observations reflect browser signals, not the intended business outcome. Requests
are attributed by their initiation within the observation window; background
tasks can still confound results. Loading is detected from newly visible semantic
busy/progress indicators or pending relevant requests, not every custom spinner.

**Community credit:** Inspired by feedback on RAMZISS's GhostButton article on X,
suggesting a small fixture site to distinguish a dead button, a client-side
update and a failed request. Thank you for helping improve the project!

## How it works

```mermaid
flowchart LR
    A[Authorized URL] --> B[Chromium]
    B --> C[DOM and network evidence]
    B --> D[Mobile viewport]
    C --> E[Severity and review report]
    D --> E
    E --> F[Dashboard / JSON / fix brief]
```

## Important limitations

GhostButton is an early preview. It scans one page and a bounded set of links and controls; it does not verify backend business logic, authenticate, or generally detect hardcoded/mock data. HEAD responses may not match GET responses. Legitimate controls and delayed changes may be flagged. The score is a heuristic (12 points per error, 5 per warning, 2 per review), not certification.

Only test authorized targets, preferably staging with disposable data. Non-read HTTP methods are blocked, but GET requests, scripts, WebSockets and navigation can have side effects. This is not a security sandbox. Reports can contain private URLs, text or screenshots. Review before sharing. The server binds to loopback and is not suitable for public or multi-tenant hosting.

## Development

```bash
python -m unittest discover -s tests -v
```

The bundled browser tests cover the original demo, offline fixtures and the Playground oracle on desktop/mobile. CI tests Ubuntu, Windows and macOS and uploads a measured Playground audit per OS. See [verification notes](docs/verification.md) and the GitHub Actions workflow for current test status.

## Roadmap

- [ ] Multi-page scanning with route allowlists
- [ ] User-defined interaction scripts and assertions
- [x] Per-interaction screenshot evidence
- [ ] Optional source-code analysis for suspected mock data
- [ ] Authenticated staging sessions
- [ ] Browser extension

Contributions and reproducible bug reports are welcome. See [Contributing](CONTRIBUTING.md), [Security](SECURITY.md), and [Changelog](CHANGELOG.md).

## Created by RAMZISS

Maintained by [@ramz1ss](https://github.com/ramz1ss). MIT licensed. If GhostButton helps you ship a better product, consider starring the repository.

**Ship what works.**
