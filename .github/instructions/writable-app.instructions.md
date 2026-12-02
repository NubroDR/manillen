---
description: "Use when changing the beheer-app (writable Shiny NAS app), its player/table allocation, scoring, reserve assignments, publishing, or persistent CSV/Excel data handling."
name: "Beheer-app (writable Shiny NAS app)"
applyTo:
  - "app.py"
  - "manillen_functions.py"
  - "score_functions.py"
  - "reserve_assignments.py"
  - "github_publish.py"
  - "www/**"
---

# Beheer-app guidance

- `app.py` is the beheer-app: the writable NAS application for the organiser (tabs Vandaag, Speeldag, Scorebladen, Scores invoeren, Beheer). Overviews for viewing (standings, playdays, Hall of Fame, pairings) belong on the public site, not here. Keep UI/session behavior there and reuse the focused helper modules for pairing, score, reserve-assignment, and GitHub workflow-dispatch logic.
- Resolve project and data paths from the source file location, not the process working directory.
- Keep persistent records in the existing CSV formats under `data/`; preserve unrelated dates/rows when updating date-specific data.
- Change players and locations of an active ID version only through `manillen_core/registry_admin.py` (atomic write, whole-version validation, restore on failure); resolve every reference before writing anything, so a failed save never leaves partial changes such as raised partner counts.
- The public site is read-only. Do not treat the published snapshot or `preview_data/` as the authoritative store.
- Keep the beheer-app visually aligned with the public site (`www/manillen.css` shares the tokens, header, menu and light/dark theme of `site/styles.css`).
- Keep user-provided names safe when rendering HTML, and never display or log the GitHub token.
- When changing score, pairing, or reserve behavior, check its effect on the Vandaag and Beheer tabs, generated scorebladen, the derived JSON snapshot, and the public site.
