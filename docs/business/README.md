# Business Brief — `docs/business/`

This directory contains the project owner's **six-section business
brief** — a structured walk-through written for recruiters, project
stakeholders, and non-ROS reviewers, covering:

1. **业务需求 (Business need)** — why the work had to be done
2. **数据形态 (Data shape)** — what flows in, what flows out
3. **方案 / 算法 (Approach / algorithm)** — why each component was chosen
4. **关键实现 (Key implementation)** — how it was turned into a system
5. **指标 / 效果 (Metrics / outcomes)** — how success is defined
6. **复盘 (Retrospective)** — pitfalls, risks, next steps

The corresponding technical evidence (scripts, validation reports,
configuration diffs) lives elsewhere under `ros_workspace/` and the
rest of `docs/`.

## Files

| File | Format | Purpose |
|---|---|---|
| `six_section_brief.docx` | Microsoft Word | Open in Word / Google Docs for printing or sharing with stakeholders |
| `six_section_brief.md` | Markdown | Read directly on GitHub; same content |
| `README.md` (this file) | Markdown | Directory index |

## Sanitization note

Both files in this directory are **sanitized** — all OEM-proprietary
identifiers (plugin names, internal IPs, contact emails, hostnames,
service IDs, camera serial numbers) have been replaced with
`[OEM …]` placeholders. The unsanitized original Word document
(`Woosh底盘开源控制系统替换项目_六段式业务讲解_v3.docx`) is kept in the
private companion repository (`woosh-reverse-engineering-journal`)
under `docs/business_brief_original/six_section_brief_v3.docx`.

If your reviewer needs the unsanitized version, request it through a
private channel rather than via a public link.