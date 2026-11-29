#!/usr/bin/env bash
VBM="/c/Program Files/Oracle/VirtualBox/VBoxManage.exe"
VM=quarantine

state() {
  "$VBM" showvminfo "$VM" --machinereadable | grep -E '^cableconnected1=' | sed 's/cableconnected1=/link: /; s/"//g; s/on/up/; s/off/down/'
}

case "$1" in
  up)   "$VBM" controlvm "$VM" setlinkstate1 on || exit 1 ;;
  down) "$VBM" controlvm "$VM" setlinkstate1 off || exit 1 ;;
  status|"") ;;
  *) echo "usage: $0 up|down|status" >&2; exit 2 ;;
esac
state
