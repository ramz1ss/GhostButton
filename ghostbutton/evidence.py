"""Interaction evidence and conservative classification, independent of fixture IDs."""


def classify(*, changed=False, network=(), errors=(), busy=False, dialog=False,
             popup=False, click_error=None):
    """Classify observed signals, not the intended business outcome."""
    if click_error:
        return ("inconclusive", "probe_inconclusive", "Click could not be verified.",
                "Check visibility, overlays, navigation and the click timeout.")
    if errors:
        return ("fail", "runtime_error", "Uncaught JavaScript exception after activation.",
                "Inspect the exception and fix the event handler.")
    if any(r.get("state") == "failed" or (r.get("status") or 0) >= 400 for r in network):
        return ("fail", "network_failure", "An interaction request failed.",
                "Inspect the failing endpoint, HTTP status and browser network log.")
    if any(r.get("state") == "blocked" for r in network):
        return ("inconclusive", "write_blocked", "A non-read request was blocked by the scanner.",
                "Verify the write operation manually on a disposable staging environment.")
    if busy or any(r.get("state") == "pending" for r in network):
        return ("inconclusive", "loading_pending", "Loading or a request persisted at the observation deadline.",
                "Check loading-state cleanup, request timeouts and retry handling; verify with a longer wait.")
    if any(200 <= (r.get("status") or 0) < 300 for r in network):
        return ("pass", "network_success", "A successful HTTP response was observed.",
                "Verify the business result separately; HTTP success does not prove correctness.")
    if changed or dialog or popup:
        return ("pass", "client_side" if not network else "observable_response",
                "Observable UI, navigation, dialog or popup response.",
                "No network request is required for a client-side interaction.")
    if network:
        return ("inconclusive", "probe_inconclusive", "Network activity without a verified outcome.",
                "Inspect the request and confirm the intended result manually.")
    return ("inconclusive", "unresponsive", "No observable button response within the observation window.",
            "Check the click handler, disabled logic and delayed or invisible effects; verify manually.")
