"""Start the daily build at a fixed UTC time, keep the chain alive, and mail
an alarm when today's build does not succeed.

GitHub's own schedule on this repo fires about once a day at a random hour
(observed: 4-10h late). So a job sleeps until the target, re-dispatching
itself every 5h30 (under the 6h job cap), then starts both build workflows.
A job that lands after the target with no build today starts the build at
once (catch-up) so a late start never loses the day.

The alarm goes through the Apps Script web app (OVERROUND_KEY secret), which
mails the owner - the same route as the daily email, no extra account.
"""
import json, os, subprocess, sys, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

TARGET_H, TARGET_M = 6, 45      # UTC, ~2h before the 08:45 Europe/London send
WINDOW = 45                     # minutes after target that still count as on time
MAX_SLEEP = 5 * 3600 + 30 * 60  # GitHub kills a job at 6h
WAIT_RUN = 120                  # seconds to wait for a dispatched run to appear
WAIT_BUILD = 25 * 60            # seconds to wait for today's build to finish
EXEC = ("https://script.google.com/macros/s/"
        "AKfycby1I6eZUoHCXvy79e3xTUCYLJnuG7Zf8iX1HGPFcs2G1uibrckki0JHTJreyU0xLX-h/exec")


def decide(now, built_today):
    """('dispatch', 0) | ('sleep', seconds)"""
    today = now.replace(hour=TARGET_H, minute=TARGET_M, second=0, microsecond=0)
    if not built_today and now >= today:
        return ("dispatch", 0)          # due now, or catching up after a late start
    nxt = today if now < today else today + timedelta(days=1)
    return ("sleep", min((nxt - now).total_seconds(), MAX_SLEEP))


def gh(*args):
    subprocess.run(["gh", *args], check=True)


def alert(msg):
    key = os.environ.get("OVERROUND_KEY", "")
    if not key:
        print("ALARM (no key, not mailed):", msg, flush=True)
        return
    qs = urllib.parse.urlencode({"k": key, "a": "alert", "m": msg[:150]})
    try:
        print("alarm:", urllib.request.urlopen(EXEC + "?" + qs, timeout=30).read().decode()[:200], flush=True)
    except Exception as e:
        print("alarm failed:", e, flush=True)


def last_daily():
    """Newest daily.yml run as {createdAt, status, conclusion}, or None."""
    runs = json.loads(subprocess.check_output(
        ["gh", "run", "list", "--workflow", "daily.yml", "--limit", "1",
         "--json", "createdAt,status,conclusion"], text=True))
    return runs[0] if runs else None


def built_today(now, r):
    return bool(r) and r["createdAt"][:10] == now.strftime("%Y-%m-%d")


if __name__ == "__main__":
    try:
        now = datetime.now(timezone.utc)
        r = last_daily()
        today_built = built_today(now, r)
        if today_built and r["conclusion"] != "success" and r["status"] == "completed":
            alert("daily build %s for %s" % (r["conclusion"], r["createdAt"]))
        verdict, secs = decide(now, today_built)
        print(now.isoformat(), verdict, int(secs), flush=True)
        if verdict == "sleep":
            time.sleep(secs)
            gh("workflow", "run", "wake.yml")     # next job re-decides after the sleep
            sys.exit(0)
        gh("workflow", "run", "daily.yml")
        gh("workflow", "run", "multibook.yml")
        end = time.time() + WAIT_RUN
        while time.time() < end and not built_today(datetime.now(timezone.utc), last_daily()):
            time.sleep(5)
        if not built_today(datetime.now(timezone.utc), last_daily()):
            alert("dispatched daily.yml but no run appeared")
        else:
            end = time.time() + WAIT_BUILD
            r = last_daily()
            while time.time() < end and r["status"] != "completed":
                time.sleep(20)
                r = last_daily()
            print("daily run", r["status"], r["conclusion"], flush=True)
            if r["conclusion"] != "success":
                alert("daily build %s for %s" % (r["conclusion"] or r["status"], r["createdAt"]))
        gh("workflow", "run", "wake.yml")         # keeps the timer alive for tomorrow
    except Exception as e:
        alert("wake job error: %r" % e)
        raise
