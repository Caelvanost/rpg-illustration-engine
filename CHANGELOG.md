# Changelog

## 2026-12-18 — AA1 anatomical assignment prototype

- Added `RPGAnatomicalAssignment` for conservative diagnostic mapping of DWPose body skeletons to regional character slots A–F.
- Added an opt-in `body_for_assignment` option to automatic hand detection, with same-inference person indices and no body inference by default.
- AA1 validates image and mask digests, handles missing and conflicting evidence without guessing, and never modifies face/hand regions, detailer plans or approvals.
- Wired AA1 into the public canonical workflow (disabled by default) and local Debug Markdown/ZIP exports; added a safe local migration for preexisting personal workflows.
- Added synthetic CPU regression tests and updated README, roadmap and AGENTS.
- **Validation status:** canonical graph link/cycle checks passed at edit time. Python unit tests, personal-workflow migration and native ComfyUI/DWPose execution have **not** been run. AA2–AA6 remain pending.

### Preceding work

Earlier technical decisions and experiment notes are preserved in `AGENTS.md` and `roadmap.md`. This file starts with the AA1 change; it is not a reconstructed history.
