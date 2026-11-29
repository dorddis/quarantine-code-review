#!/usr/bin/env bash
# Waits for the VM, clones the given GitHub repos into ~/vet as sid (hooks disabled, nothing run),
# then exports each to $QUARANTINE_HOME/review/<name> (default ~/VMs).  Usage: clone_and_export.sh owner/repo ...
VMS="${QUARANTINE_HOME:-$HOME/VMs}"
S=(ssh -i "$HOME/.ssh/quarantine_vm" -p 2222 -o BatchMode=yes -o ConnectTimeout=10 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 -o UserKnownHostsFile="$VMS/known_hosts" sid@127.0.0.1)
for i in $(seq 1 30); do timeout 30 "${S[@]}" true 2>/dev/null && break; sleep 10; done
timeout 30 "${S[@]}" 'uptime' || { echo VM_UNREACHABLE; exit 1; }
for r in "$@"; do
  n=${r#*/}
  timeout 900 "${S[@]}" "mkdir -p ~/vet && cd ~/vet && { [ -d $n ] || GIT_TERMINAL_PROMPT=0 git -c core.hooksPath=/dev/null clone --depth 1 -q https://github.com/$r.git $n; } && echo \"$r \$(git -C $n rev-parse --short HEAD) files=\$(git -C $n ls-files | wc -l)\"" || echo "CLONE_FAILED $r"
  timeout 600 bash "$VMS/tools/export_for_review.sh" "$n" || echo "EXPORT_FAILED $n"
done
echo ALL_DONE
