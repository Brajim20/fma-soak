#!/bin/zsh
# Runs the triage agent when the soak has saved new results (launchd, 07:45, after the 07:00 audit has written its report, and 17:00: agent/com.fleetdm.qa.fma-triage.plist).
# Twice a day on purpose: by then most findings have the other host's rerun (crosshost.py), so the agent decides with both.
# Cheap when nothing changed: one git fetch. When the `results` branch moved, triage-agent.sh runs on up to
# FMA_TRIAGE_MAX apps (it skips apps already decided, so a run with nothing new ends in seconds), then a macOS
# notification says what's ready. One run at a time (triage-agent.sh's lock); a run that fails leaves the branch unmarked so the next tick retries.
#   pause: touch ~/.fma-triage-paused     resume: rm ~/.fma-triage-paused
export PATH=$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin
HERE=${0:A:h}; REPO=${HERE:h}
OUTROOT=${FMA_TRIAGE_OUT:-$HOME/Documents/GitHub/fleet-playwright/qa-stuff/fma-soak/triage}
SEEN=$OUTROOT/last-results-sha
[[ -f ~/.fma-triage-paused ]] && exit 0
mkdir -p $OUTROOT
[[ -d $OUTROOT/.agent-running ]] && exit 0   # a run is going (triage-agent.sh holds the lock)
# A failed fetch used to exit 0 silently: 2026-12-05 17:00 and 2026-12-06 07:45 both hit "Could not resolve host:
# github.com" (the Mac just woke, DNS not up yet) and nothing triaged for ~27 h. Retry once after a minute, then log
# it and say so in a notification, with how many runs in a row have missed.
MISSED=$OUTROOT/fetch-failures
if ! err=$(git -C $REPO fetch -q origin results 2>&1); then
  sleep ${FMA_TRIAGE_FETCH_RETRY:-60}
  if ! err=$(git -C $REPO fetch -q origin results 2>&1); then
    n=$(( $(cat $MISSED 2>/dev/null || echo 0) + 1 )); echo $n > $MISSED
    lines=("${(@f)err}"); err=${lines[-1]}
    echo "--- $(date '+%F %T') fetch failed (run $n in a row, no triage): $err"
    osascript -e "display notification \"Fetch failed ($n in a row), nothing triaged: ${err//\"/}. Rerun: zsh agent/watch.sh\" with title \"FMA triage\" subtitle \"skipped this run\"" 2>/dev/null
    exit 0
  fi
fi
rm -f $MISSED
sha=$(git -C $REPO rev-parse origin/results)
[[ -f $SEEN && $(cat $SEEN) == $sha ]] && exit 0
echo "--- $(date '+%F %T') results moved to ${sha:0:9}"
before=$(ls -d $OUTROOT/*/ 2>/dev/null | wc -l)
if $HERE/triage-agent.sh ${FMA_TRIAGE_MAX:-10} < /dev/null; then
  echo $sha > $SEEN
  # the notification names what's waiting in the inbox, across runs
  line=$(sed -n 3p $OUTROOT/INBOX.md 2>/dev/null | cut -d. -f2 | sed 's/^ //')
  [[ -n $line ]] && osascript -e "display notification \"${line//\"/}\" with title \"FMA triage\" subtitle \"qa-stuff/fma-soak/triage/INBOX.md\"" 2>/dev/null
  $HERE/notify-slack.sh   # no-op until ~/.config/fma-triage/slack-webhook-url exists
fi
