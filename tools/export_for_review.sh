#!/usr/bin/env bash
# Host side. Normalises ~/vet/<name> inside the VM and copies the text-only export to
# $QUARANTINE_HOME/review/<name>/ (default ~/VMs). Nothing from the export is ever executed on the host.
# Usage: export_for_review.sh <name>
set -euo pipefail
name="$1"
VMS="${QUARANTINE_HOME:-$HOME/VMs}"
KEY="$HOME/.ssh/quarantine_vm"
OPTS=(-i "$KEY" -P 2222 -o BatchMode=yes -o UserKnownHostsFile="$VMS/known_hosts")
S=(ssh -i "$KEY" -p 2222 -o BatchMode=yes -o UserKnownHostsFile="$VMS/known_hosts" sid@127.0.0.1)
scp "${OPTS[@]}" "$VMS/tools/normalise.py" sid@127.0.0.1:/home/sid/normalise.py >/dev/null
"${S[@]}" "rm -rf ~/export/$name && python3 ~/normalise.py ~/vet/$name ~/export/$name && tar -C ~/export -czf ~/export/$name.tgz $name"
dest="$VMS/review"
mkdir -p "$dest"
rm -rf "$dest/$name"
scp "${OPTS[@]}" "sid@127.0.0.1:/home/sid/export/$name.tgz" "$dest/$name.tgz" >/dev/null
tar -C "$dest" -xzf "$dest/$name.tgz" --no-same-permissions --no-same-owner
rm -f "$dest/$name.tgz"
echo "export: $dest/$name  (manifest.yaml + files/)"
