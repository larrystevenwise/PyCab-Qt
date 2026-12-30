#!/usr/bin/env bash
set -euo pipefail

unit=$(
    systemctl --user list-units --all --plain --no-legend --no-pager \
        'stevocab-pycab-*.service' |
    awk '$1 ~ /^stevocab-pycab-[[:xdigit:]]+\.service$/ &&
         $3 == "active" && $4 == "running" {print $1}'
)

if [[ -z "$unit" || "$unit" == *$'\n'* ]]; then
    echo "Expected exactly one running StevoCab PyCab service." >&2
    exit 1
fi

echo "Following journal for $unit"
exec sudo journalctl -b "_SYSTEMD_USER_UNIT=$unit" $@
