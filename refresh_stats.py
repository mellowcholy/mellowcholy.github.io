"""Save completed UCGGLoL Summer Showdown matches for the site.

The public stats API rejects browser requests, so the page reads a snapshot.
Run this from the repo root whenever new matches finish:

    python refresh_stats.py

Only matches with status COMPLETED are stored. Forfeits are kept so series
records stay honest; their games list is empty.
"""

from __future__ import annotations

import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

COMPETITION_ID = "248e73e3-1cb8-4d50-b17b-a495c449b1f8"
API = "https://api.ezmode.gg"
ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data" / "tournament.json"


def get_json(url: str):
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "ucgg-stats-snapshot",
        },
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def completed_matches():
    page = 0
    while True:
        url = (
            f"{API}/public/matches?competitionId={COMPETITION_ID}"
            f"&status=COMPLETED&size=100&page={page}"
        )
        payload = get_json(url)
        for match in payload.get("items") or []:
            yield match
        if not payload.get("hasNext"):
            return
        page += 1


def main():
    matches = []
    definitions = {}
    competition_name = None

    for summary in completed_matches():
        competition_name = competition_name or summary.get("competitionName")
        stats_url = (
            f"{API}/public/competitions/{COMPETITION_ID}/matches/{summary['id']}/stats"
        )
        stats = get_json(stats_url)
        for definition in stats.get("definitions") or []:
            definitions[(definition.get("scope"), definition.get("statKey"))] = definition
        timing = summary.get("timing") or {}
        matches.append(
            {
                "id": summary.get("id"),
                "stageName": summary.get("stageName"),
                "stageIndex": summary.get("stageIndex"),
                "roundNumber": summary.get("roundNumber"),
                "bestOf": summary.get("bestOf"),
                "outcome": summary.get("outcome"),
                "playedAt": timing.get("startedAt")
                or timing.get("endedAt")
                or timing.get("displayAt"),
                "endedAt": timing.get("endedAt"),
                "sides": [
                    {
                        "slot": side.get("slot"),
                        "entrantId": side.get("entrantId"),
                        "name": side.get("name"),
                        "logoUrl": side.get("logoUrl"),
                        "score": side.get("score"),
                        "result": side.get("result"),
                        "winner": side.get("winner"),
                    }
                    for side in summary.get("sides") or []
                ],
                "games": stats.get("games") or [],
            }
        )

    matches.sort(key=lambda match: match.get("playedAt") or "")
    ordered_definitions = sorted(
        definitions.values(),
        key=lambda definition: (
            definition.get("scope") or "",
            definition.get("position") if definition.get("position") is not None else 999,
            definition.get("statKey") or "",
        ),
    )
    snapshot = {
        "fetchedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "competitionId": COMPETITION_ID,
        "competitionName": competition_name,
        "definitions": ordered_definitions,
        "matches": matches,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
    played = sum(len(match["games"]) for match in matches)
    print(f"wrote {OUT}")
    print(f"{len(matches)} completed matches, {played} games, {len(ordered_definitions)} stat definitions")


if __name__ == "__main__":
    main()
