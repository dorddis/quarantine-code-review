#!/usr/bin/env bash
set -euo pipefail
VBM="/c/Program Files/Oracle/VirtualBox/VBoxManage.exe"
VM=quarantine
BASE="${QUARANTINE_HOME_WIN:?set QUARANTINE_HOME_WIN to a Windows path, e.g. C:\\VMs}"
DISK="$BASE\\$VM\\$VM.vdi"

"$VBM" createvm --name "$VM" --ostype Ubuntu24_LTS_64 --basefolder "$BASE" --register
"$VBM" modifyvm "$VM" --memory 4096 --cpus 2 --vram 16 --graphicscontroller vmsvga \
  --nic1 nat --nat-localhostreachable1 off \
  --natpf1 "ssh,tcp,127.0.0.1,2222,,22" \
  --clipboard-mode disabled --drag-and-drop disabled \
  --audio-enabled off --usb-ohci off --usb-ehci off --usb-xhci off
"$VBM" createmedium disk --filename "$DISK" --size 61440 --variant Standard
"$VBM" storagectl "$VM" --name SATA --add sata --controller IntelAhci
"$VBM" storageattach "$VM" --storagectl SATA --port 0 --device 0 --type hdd --medium "$DISK"
"$VBM" showvminfo "$VM" --machinereadable | grep -iE '^(memory|cpus|nic1|natnet1|Forwarding|clipboard|draganddrop|SharedFolder)'
