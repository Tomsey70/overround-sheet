"""Start the daily build at a fixed UTC time.

GitHub's own schedule on this repo fires about once a day at a random hour
(observed: 4-10h late). So a job sleeps until the target, re-dispatching
itself every 5h30 (under the 6h job cap), then starts both build workflows.
"""
import json, subprocess, sys, time
from datetime import datetime, timedelta, timezone

TARGET_H, TARGET_M = 6, 45      # UTC, ~2h before the 08:45 Europe/London send
WINDOW = 45                     # minutes after target that still count as on time
MAX_SLEEP = 5 * 3600 + 30 * 60  # GitHub kills a job at 6h


def decide(now, built_today):
    """('skip', 0) | ('sleep', seconds) | ('dispatch', 0)"""
    if built_today:
        return ("skip", 0)
    t = now.replace(hour=TARGET_H, minute=TARGET_M, second=0, microsecond=0)
    if now > t + timedelta(minutes=WINDOW):
        t += timedelta(days=1)
    wait = (t - now).total_seconds()
    if wait <= 0:
        return ("dispatch", 0)
    return ("sleep", min(wait, MAX_SLEEP))


def gh(*args):
    subprocess.run(["gh", *args], check=True)


def built_today(now):
    out = subprocess.check_output(
        ["gh", "run", "list", "--workflow", "daily.yml", "--limit", "1",
         "--json", "createdAt"], text=True)
    runs = json.loads(out)
    return bool(runs) and runs[0]["createdAt"][:10] == now.strftime("%Y-%m-%d")


if __name__ == "__main__":
    now = datetime.now(timezone.utc)
    verdict, secs = decide(now, built_today(now))
    print(now.isoformat(), verdict, int(secs))
    if verdict == "skip":
        sys.exit(0)
    if verdict == "sleep":
        time.sleep(secs)
        gh("workflow", "run", "wake.yml")     # next job re-decides after the sleep
        sys.exit(0)
    gh("workflow", "run", "daily.yml")
    gh("workflow", "run", "multibook.yml")
