#!/bin/zsh
# Runs the triage agent when the soak has saved new results (launchd, 07:45, after the 07:00 audit has written its report, and 17:00: agent/com.fleetdm.qa.fma-triage.plist).
# Twice a day on purpose: by then most findings have the other host's rerun (crosshost.py), so the agent decides with both.
# Cheap when nothing changed: one git fetch. When the `results` branch moved, triage-agent.sh runs on up to
# FMA_TRIAGE_MAX apps (it skips apps already decided, so a run with nothing new ends in seconds), then a macOS
# notification says what's ready. One run at a time (triage-agent.sh's lock); a run that fails leaves the branch unmarked so the next tick retries,
# and says so in a notification with its last output line.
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
    $HERE/notify-slack.sh --failed "Skipped this run: fetch failed ($n in a row), nothing triaged. The next run retries. ${err}"
    exit 0
  fi
fi
rm -f $MISSED
sha=$(git -C $REPO rev-parse origin/results)
[[ -f $SEEN && $(cat $SEEN) == $sha ]] && exit 0
echo "--- $(date '+%F %T') results moved to ${sha:0:9}"
before=$(ls -d $OUTROOT/*/ 2>/dev/null | wc -l)
# A failed run used to say so only in the log: 2026-12-07 07:58 died on triage-agent.sh's catalog fetch ("Connection
# reset by peer") and nothing told Brayan. Keep its output (stdout and stderr both go to the launchd log anyway) so a
# failure can name its last line, on the Mac and in Slack (2026-12-09: a failed morning run left Slack silent). Exit 75 is "another run holds the lock", not a failure.
runlog=$(mktemp)
$HERE/triage-agent.sh ${FMA_TRIAGE_MAX:-10} < /dev/null 2>&1 | tee $runlog
rc=${pipestatus[1]}
if (( rc == 0 )); then
  echo $sha > $SEEN
  # the notification names what's waiting in the inbox, across runs
  line=$(sed -n 3p $OUTROOT/INBOX.md 2>/dev/null | cut -d. -f2 | sed 's/^ //')
  [[ -n $line ]] && osascript -e "display notification \"${line//\"/}\" with title \"FMA triage\" subtitle \"qa-stuff/fma-soak/triage/INBOX.md\"" 2>/dev/null
  $HERE/notify-slack.sh   # no-op until ~/.config/fma-triage/slack-webhook-url exists
elif (( rc != 75 )); then
  last=$(grep -v '^[[:space:]]*$' $runlog | tail -1 | cut -c1-140)
  echo "--- $(date '+%F %T') triage run failed (exit $rc); results stay unmarked, the next tick retries: $last"
  osascript -e "display notification \"Run failed (exit $rc), results stay queued: ${last//\"/}. Rerun: zsh agent/watch.sh\" with title \"FMA triage\" subtitle \"run failed\"" 2>/dev/null
  $HERE/notify-slack.sh --failed "Run failed (exit $rc), results stay queued for the next run: $last"
fi
rm -f $runlog
