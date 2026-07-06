# Audit Report — `docs/audit-report/`

This directory contains the **sanitized** version of the full
reverse-engineering audit report written on 2026-05-18. It documents
how the original proprietary stack was probed, what was discovered,
and where every binary / config / source-file lives on the chassis.

## What this report demonstrates (recruiter-facing)

- **Full-stack enumeration on a real production AMR chassis**, using
  SSH + ROS introspection + filesystem snapshots + `strings` on
  stripped binaries.
- **Mapping of 19 launch sub-modules → ROS nodes → source paths**.
- **122 successful file pulls, 0 failures, 12 known-developer paths
  not present on the deployed image.**
- **Critical security findings** (default SSH password, default
  hotspot PSK, self-signed TLS certificate, FTP on all interfaces).

All of these are demonstrated using a generic placeholder chassis
(`[OEM]`) and redacted identifiers — the actual OEM-proprietary
identifiers have been stripped.

## Files

| File | Format | Purpose |
|---|---|---|
| `reverse_engineering_audit.docx` | Microsoft Word | Open in Word for printing / sharing |
| `reverse_engineering_audit.md`   | Markdown     | Read directly on GitHub |
| `README.md` (this file) | Markdown | Directory index |

## Sanitization note

Both files in this directory are **sanitized** — every OEM-proprietary
identifier (product name, hostname, IP, internal path, GitLab URL,
APT repo URL, SSH / hotspot passwords, USB VID:PID pairs, internal
maintainer name, SDK binary names + versions, build hash, SDK port
numbers, plugin classes) has been replaced with `[OEM …]` /
`[INTERNAL_IP]` / `[REDACTED]` / `[OEM identifier]` placeholders.

The **unsanitized original** is in the private companion repository
under
`docs/audit_report_original/reverse_engineering_audit.docx`. It is
kept private because it contains sufficient detail to fingerprint
the deployed chassis — please do not redistribute.

## What was deliberately *not* put in the sanitized version

To keep the public version defensible, the sanitized copy omits:

- The exact `(VID:PID)` USB identifiers of OEM hardware.
- The exact `(IP, port)` pairs of SDK / web services.
- The internal GitLab / APT URLs.
- Specific SDK binary names and their version numbers.
- The hostname of the chassis.
- The internal maintainer's name.

If a reviewer needs to verify any of these, request the unsanitized
version through a private channel rather than via a public link.