<div align="center">

<img src="docs/banner.svg" alt="GhostButton — AI builds it. We check if it works." width="100%">

[![Browser tests](https://github.com/ramz1ss/GhostButton/actions/workflows/test.yml/badge.svg)](https://github.com/ramz1ss/GhostButton/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-a88aff)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB)
![Status](https://img.shields.io/badge/status-early%20preview-orange)

**Your website looks finished. Is it?**

[Quick start](#quick-start) · [Features](#what-ghostbutton-checks) · [CLI](#command-line) · [Roadmap](#roadmap) · [Contribute](CONTRIBUTING.md)

</div>

GhostButton is a local-first, open-source reality check for websites. It opens an authorized web app in a real Chromium browser, gathers evidence of observable failures and flags suspicious unfinished UI. Built for AI-assisted developers, indie hackers, founders and QA teams. No API key. No account. No subscription.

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

Open **http://127.0.0.1:8765**. Select **Try the deliberately broken demo** to run the scanner against the included test site. Or enter a URL you own or have permission to test.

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

Enable `--probe` or the dashboard checkbox. The scanner compares URL, DOM, scroll, requests, dialogs and popups after a click. No visible change within 500 ms is a **review finding**, not proof of a defect. Form-associated and unmarked buttons are excluded.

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

The bundled browser tests cover the deliberately broken demo and offline fixtures. See [verification notes](docs/verification.md) and the GitHub Actions workflow for current test status.

## Roadmap

- [ ] Multi-page scanning with route allowlists
- [ ] User-defined interaction scripts and assertions
- [ ] Per-finding screenshot evidence
- [ ] Optional source-code analysis for suspected mock data
- [ ] Authenticated staging sessions
- [ ] CI report artifacts and browser extension

Contributions and reproducible bug reports are welcome. See [Contributing](CONTRIBUTING.md), [Security](SECURITY.md), and [Changelog](CHANGELOG.md).

## Created by RAMZISS

Maintained by [@ramz1ss](https://github.com/ramz1ss). MIT licensed. If GhostButton helps you ship a better product, consider starring the repository.

**Ship what works.**
