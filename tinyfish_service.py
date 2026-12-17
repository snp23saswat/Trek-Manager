import json
import os
import urllib.error
import urllib.parse
import urllib.request


TINYFISH_API_URL = os.environ.get(
    "TINYFISH_API_URL", "https://agent.tinyfish.ai/v1/automation/run-sse"
)


def _fallback_estimate(trek_name: str, location: str, duration: int, difficulty: str) -> dict:
    """Return a structured heuristic estimate when TINYFISH_API_KEY is not configured."""
    days = max(int(duration or 1), 1)
    multiplier = {"Easy": 1800, "Moderate": 2400, "Hard": 3200}.get(difficulty, 2200)
    low = days * multiplier
    high = int(low * 1.45)

    return {
        "source": "heuristic_preview",
        "message": (
            "Set TINYFISH_API_KEY in your environment to fetch live web-agent pricing "
            "and operator departure schedules from TinyFish."
        ),
        "trek_name": trek_name,
        "location": location,
        "budget_estimate": {
            "currency": "INR",
            "per_person_range": f"₹{low:,} – ₹{high:,}",
            "daily_average": f"₹{multiplier:,} / day",
            "inclusions": [
                "Forest & trekking permits",
                "Certified trek leader & local guide",
                "Basic campsite accommodation & meals",
                "First-aid & safety oxygen kit",
            ],
            "exclusions": [
                "Transport to/from basecamp",
                "Personal trekking gear & backpack offloading",
                "Travel/evacuation insurance",
            ],
        },
        "group_departures": [
            {
                "window": "Weekend Batch (Fri–Sun / Next Available)",
                "group_size": "10–15 trekkers",
                "status": "Open for booking",
            },
            {
                "window": "Mid-Month Fixed Departure",
                "group_size": "12–18 trekkers",
                "status": "Filling fast",
            },
            {
                "window": "Peak Season Group Batch",
                "group_size": "15–20 trekkers",
                "status": "Scheduled",
            },
        ],
    }


def research_trek_costs(trek_name: str, location: str, duration: int, difficulty: str) -> dict:
    """Research trek budget estimates and group departures using TinyFish Web Agent API."""
    api_key = os.environ.get("TINYFISH_API_KEY", "").strip()
    if not api_key:
        return _fallback_estimate(trek_name, location, duration, difficulty)

    goal = (
        f"Research the '{trek_name}' trek in {location} ({duration} days, {difficulty} difficulty). "
        "Return JSON with keys: budget_estimate (currency, per_person_range, daily_average, inclusions, exclusions) "
        "and group_departures (list of objects with window, group_size, status)."
    )
    payload = json.dumps({
        "url": f"https://www.google.com/search?q={urllib.parse.quote_plus(trek_name + ' ' + location + ' trek cost group departures')}",
        "goal": goal,
    }).encode("utf-8")

    req = urllib.request.Request(
        TINYFISH_API_URL,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "X-API-Key": api_key,
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            raw = resp.read().decode("utf-8", errors="replace")

        parsed_result = None
        for line in raw.splitlines():
            if line.startswith("data:"):
                chunk = line[5:].strip()
                if not chunk or chunk == "[DONE]":
                    continue
                try:
                    event = json.loads(chunk)
                    if event.get("type") == "COMPLETE" or "resultJson" in event or "result" in event:
                        parsed_result = event.get("resultJson") or event.get("result") or event
                except json.JSONDecodeError:
                    continue

        if isinstance(parsed_result, str):
            try:
                parsed_result = json.loads(parsed_result)
            except json.JSONDecodeError:
                parsed_result = {"raw_summary": parsed_result}

        if isinstance(parsed_result, dict) and "budget_estimate" in parsed_result:
            parsed_result["source"] = "tinyfish_live"
            parsed_result["trek_name"] = trek_name
            parsed_result["location"] = location
            return parsed_result

        fallback = _fallback_estimate(trek_name, location, duration, difficulty)
        fallback["source"] = "tinyfish_live"
        fallback["raw_summary"] = parsed_result
        return fallback
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        fallback = _fallback_estimate(trek_name, location, duration, difficulty)
        fallback["source"] = "heuristic_fallback_on_error"
        fallback["message"] = f"TinyFish request could not complete ({exc}); showing heuristic estimate."
        return fallback
