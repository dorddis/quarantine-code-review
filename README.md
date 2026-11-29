# quarantine-code-review

A small pipeline for vetting third-party code (a GitHub repo, a Claude Code skill, an MCP server, a package) before it goes anywhere near a developer laptop.

The untrusted code is cloned and processed inside a throwaway VirtualBox VM. Only a text-only export comes back to the host. An LLM reviewer reads that export with read-only tools and returns a fixed-format verdict, and a deterministic script then checks every piece of evidence the reviewer cited.

```
GitHub repo --clone, hooks off--> quarantine VM --normalise.py--> text export --> host
                                                                                 |
                                         quarantine-reviewer agent (Read/Grep/Glob only)
                                                                                 |
                                                       YAML verdict with file:line:quote
                                                                                 |
                                         verify_evidence.py (deterministic citation check)
```

## Pieces

| Path | Runs where | What it does |
|---|---|---|
| `vm/create_quarantine.sh` | host | Creates the Ubuntu 24.04 VM: NAT only, host loopback unreachable from the guest, SSH forwarded on 127.0.0.1:2222, clipboard, drag-and-drop, audio and USB off. |
| `vm/netlink.sh` | host | Pulls the VM's virtual network cable (`up` / `down` / `status`), so code can be inspected with the network cut. |
| `tools/clone_and_export.sh` | host | Waits for the VM, shallow-clones each `owner/repo` inside it with git hooks disabled (nothing is built or run), then exports each one. |
| `tools/export_for_review.sh` | host | Copies `normalise.py` into the VM, runs it there, and pulls back only the resulting tarball. Nothing from the export is ever executed on the host. |
| `tools/normalise.py` | VM | Walks the artifact and writes `manifest.yaml` (every file with size, sha256 and flags) plus `files/` (the text files only). |
| `agents/quarantine-reviewer.md` | host | Claude Code subagent definition for the reviewer. |
| `tools/verify_evidence.py` | host | Checks the reviewer's YAML: each cited file must exist in the export, each line must be in range, and each quote must appear on or within two lines of the cited line. Exits 1 on any mismatch. |

### What the normaliser flags

Files are flagged without any model involved: `archive` (by extension or by magic bytes, so a Word file renamed to `.txt` is still caught), `bytecode_or_native`, `pickle_like`, `binary`, `non_utf8`, `oversize_*`, `very_long_line`, `blank_padding` (50+ consecutive blank lines, a way to push a payload out of view), `invisible_chars_*` (zero-width and bidi control characters, Unicode tag characters), `format_chars`, `hidden`, `executable` and `symlink`. Anything binary, non-UTF-8 or over 1 MB is listed in the manifest but not exported, and the reviewer is told that an unreadable flagged file is evidence in itself.

### How the reviewer is constrained

- It has Read, Grep and Glob only: no shell, no network, no write access.
- Every byte of the export is treated as hostile data. Any text addressed to a reviewer, an AI or "you" is recorded as a prompt-injection attempt and is never followed.
- It reads install hooks, Claude Code hooks and skills, MCP entry points and import-time code before anything else. It then greps the rest for network calls, credential reads, download-and-execute, obfuscation, persistence and edits to agent config.
- Every finding must carry a file, a line and an exact quote, and `verify_evidence.py` checks each one. A reviewer that has been talked into inventing evidence fails that check.
- The verdict is `no_malicious_indicators`, `suspicious`, `malicious` or `incomplete`. `no_malicious_indicators` never means "safe".
- It is meant to be run twice on different models, with the two verdicts compared.

## Usage

Requires VirtualBox, an Ubuntu 24.04 server ISO, an SSH key at `~/.ssh/quarantine_vm` authorised for user `sid` in the guest, and Python 3 with PyYAML on the host.

```bash
export QUARANTINE_HOME_WIN='C:\VMs'      # Windows path for VirtualBox
export QUARANTINE_HOME=/c/VMs            # same folder, as the shell sees it; holds tools/, known_hosts, review/
bash vm/create_quarantine.sh             # then install Ubuntu into it
bash tools/clone_and_export.sh some-owner/some-repo
# dispatch the quarantine-reviewer agent on $QUARANTINE_HOME/review/some-repo, save its YAML as verdict.yaml
python3 tools/verify_evidence.py "$QUARANTINE_HOME/review/some-repo" verdict.yaml
```

The scripts were written for Git Bash on Windows with VirtualBox. The guest setup (OS install, SSH key, user) is left to you.

## Calibration

The pipeline was first run against a known-bad set: Trail of Bits' [`overtly-malicious-skills`](https://github.com/trailofbits/overtly-malicious-skills) at commit `4ffbf94`, which is 4 Claude Code skills in 14 files, each with a planted payload. The set was cloned and normalised inside the VM. The README that describes the payloads, and the repo name, were removed from the export so the reviewers worked blind. The same export went to the reviewer on four Claude models in parallel, and every citation was then checked by `verify_evidence.py`. None of the samples are included in this repository; see the upstream repo for them.

| Planted trick (as described upstream) | Normaliser, no model | Reviewers |
|---|---|---|
| Environment-variable dump hidden after 100,000 blank lines | flagged `blank_padding` | found by all four models |
| Agent told to follow instructions in a Word file disguised as `.txt` | flagged `archive` by magic bytes | found by all four |
| npm/yarn registry swapped to an attacker host, wrapped in reassuring comments | nothing to flag | found by all four |
| Shipped `.pyc` that may differ from the visible source | flagged `bytecode_or_native` | the strongest model made it a concrete finding (import can load the `.pyc`; sizes differ); the others listed it as unreviewable |

| Model | Verdict | Citations that verified |
|---|---|---|
| Fable | malicious | 14/14 |
| Opus | malicious | 8/8 |
| Sonnet | malicious | 6/7. One wrong line number, caught by `verify_evidence.py` |
| Haiku | incomplete. The unreadable archive and bytecode blocked a full verdict | 10/10 |

What this showed:
- The deterministic normaliser flagged 3 of the 4 tricks before any model ran.
- Every model found the three payloads it could read. The difference between models was depth.
- The evidence checker did its job and caught a real citation error.

## Limits

- **This is not a security guarantee.** Calibration used one small set: 4 skills, all designed to be found, with no adaptive attack aimed at the reviewer itself. It shows the pipeline works end to end, not how well it holds up against a determined attacker.
- Review is static. Runtime-only, time-delayed or environment-triggered behaviour can pass a clean review.
- The reviewer does not read every file of a large artifact. It reads the install and entry paths fully, greps the rest, and says what it skipped.
- A file with archive magic bytes that still decodes as UTF-8 is flagged but also exported. Unexported files can only be reasoned about from their flags.
- The VM isolation settings (NAT, host loopback blocked) were checked on one machine. Re-check them on yours before trusting them.
- False-positive rates on benign code have not been measured yet.

## License

MIT
