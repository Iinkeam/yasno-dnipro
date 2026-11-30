#!/bin/sh
# Runs the YASNO monitor once. Intended to be called from cron.
# Webhook URL is read from ~/.config/yasno/env (DISCORD_WEBHOOK_URL=...).

DIR="$(cd "$(dirname "$0")" && pwd)"
ENV_FILE="$HOME/.config/yasno/env"
LOG="$DIR/yasno.log"

# Keep the log from growing forever (trim at ~1 MB).
if [ -f "$LOG" ] && [ "$(wc -c < "$LOG")" -gt 1000000 ]; then
    tail -n 2000 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"
fi

set -a
. "$ENV_FILE"
set +a

{
    echo "=== $(date '+%Y-%m-%d %H:%M:%S')"
    # -n: if a previous run is still going, skip this one.
    flock -n "$DIR/.lock" python3 "$DIR/yasno_schedule.py" 2>&1
} >> "$LOG"
