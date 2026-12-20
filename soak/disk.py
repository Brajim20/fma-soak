"""Low-disk watchdog, run beside hosts.py and stuck.py in the watch job every 30 min.

On 2026-11-05 host 631 ran down to 0.17 GB free (Affinity, OneDrive and Docker alone were 9.3 GB): fleetd could
barely run a script, its queue stopped moving and every cycle there was a spurious failure, for hours, unnoticed.

Reads each soak host's free space from Fleet's host details (gigs_disk_space_available), not a live query, so it
works when the host is too full to answer one. A host below disk.min_gb alerts once (exit 1 with ::error:: lines;
ci/alert.sh opens or comments on the "Soak host low on disk" issue), and once more when it's back above
disk.min_gb + disk.hysteresis_gb. While it stays below disk.min_gb it alerts again every disk.remind_hours, with how
many cycles it has skipped for low disk: 862 alerted once on 2026-12-15, then skipped ~4,600 cycles over four days
with nothing more said. Other checks in between only print.

  python3 disk.py
"""
import datetime, glob, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import runner as R

PATH = os.path.join(R.WS, "results", "state", "disk.json")


def _utc(s):
    return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def disk_skips(host, since):
    """Soak records for this host skipped for low disk on or after the day `since` falls on (UTC date; the record
    folders are in the tester's local time, so this can count a few hours either side)."""
    day = (since or "")[:10]
    n = 0
    for f in glob.glob(os.path.join(R.WS, "results", "soak", "*", f"*-{host}-*.json")):
        if os.path.basename(os.path.dirname(f)) < day:
            continue
        try:
            if "low on disk" in str(json.load(open(f)).get("outcome", "")):
                n += 1
        except (OSError, ValueError):
            pass
    return n


def check(now=None):
    now = now or datetime.datetime.now(datetime.timezone.utc)
    cfg = R.CFG.get("disk", {})
    remind = datetime.timedelta(hours=cfg.get("remind_hours", 24))
    low, back = cfg.get("min_gb", 5), cfg.get("min_gb", 5) + cfg.get("hysteresis_gb", 2)
    st = json.load(open(PATH)) if os.path.exists(PATH) else {}
    alerts = []
    for plat, hosts in R.CFG["hosts"].items():
        for host in hosts:
            code, d = R.api("GET", f"/hosts/{host}")
            h = d.get("host") if code == 200 else None
            free = h.get("gigs_disk_space_available") if h else None
            if free is None:
                print(f"{plat} host {host}: no disk figure from Fleet ({code}); not judged this check")
                continue
            was = st.get(str(host))
            if free < low and not was:
                st[str(host)] = {"since": h.get("seen_time"), "free_gb": free, "alerted_at": now.isoformat()}
                alerts.append(f"{plat} host {host} ({h.get('hostname')}): {free} GB free, below {low} GB; installs "
                              f"there will start failing. Uninstall apps the soak doesn't need, or grow the disk.")
                print(f"{plat} host {host}: LOW, {free} GB free")
            elif was and free < low and now - (_utc(was.get("alerted_at")) or _utc(was.get("since")) or now) >= remind:
                was["alerted_at"] = now.isoformat()
                since = _utc(was.get("since"))
                hours = int((now - since).total_seconds() // 3600) if since else None
                alerts.append(f"{plat} host {host} ({h.get('hostname')}): still below {low} GB"
                              + (f" after {hours} h" if hours is not None else "")
                              + f", {free} GB free; {disk_skips(host, was.get('since'))} soak cycles skipped for low disk"
                              f" since it went low. Uninstall apps the soak doesn't need, or grow the disk.")
                print(f"{plat} host {host}: STILL LOW, {free} GB free (reminder)")
            elif was and free >= back:
                del st[str(host)]
                print(f"{plat} host {host}: disk OK again, {free} GB free (was {was['free_gb']} GB)")
            else:
                print(f"{plat} host {host}: {free} GB free" + (" (low, already alerted)" if was else ""))
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    json.dump(st, open(PATH, "w"), indent=1)
    for a in alerts:
        print(f"::error::{a}")
    return not alerts


if __name__ == "__main__":
    sys.exit(0 if check() else 1)
