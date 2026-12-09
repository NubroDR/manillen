---
description: "Use when changing the public site (static GitHub Pages frontend), its derived JSON snapshot, the preview, or the Pages workflows."
name: "Public Site"
applyTo:
  - "site/**"
  - "manillen_core/**"
  - "generate_static_snapshot.py"
  - "build_static_site.py"
  - "publish_mirror.py"
  - "github_publish.py"
  - "preview_data/**"
  - ".github/workflows/publish-mirror.yml"
  - ".github/workflows/deploy-pages.yml"
  - "docs/**/*.md"
---

# Public site guidance

- The public site (frontend) is the static site in `site/`, live at https://nubrodr.github.io/manillen/ since 2026-12-02. It only reads derived JSON (and the scorebladen of coming playdays) generated from a datastore by `generate_static_snapshot.py` with the helpers in `manillen_core/`; it never writes data.
- `github_publish.py` uploads one `static_snapshot.zip` that holds only the derived JSON and the Excel scorebladen of playdays without scores (`scoresheets/<date>.xlsx`, each named with its SHA-256 by its playday); never upload source CSVs, backups, or private reports through this path.
- `publish_mirror.py` assembles either a local datastore snapshot or the uploaded archive into a new, empty output directory. The Pages workflow uses the archive and writes only generated site assets, JSON and those scorebladen to `docs/`. Keep the workflow file name `publish-mirror.yml`: the NAS calls it through `GITHUB_WORKFLOW`.
- `docs/` is generated output. Change the source or build scripts, then regenerate through the workflow; do not hand-edit generated runtime files in `docs/`.
- After each completed and locally validated feature that changes the public site, deploy it to the separate preview repository `NubroDR/manillen-preview` at https://nubrodr.github.io/manillen-preview/ so the user can review it. This is standing user authorization; do not ask for per-deploy approval. Confirm the Pages workflow succeeds and check the preview before reporting completion. Public-site changes reach `main` (and so the live site at the next publication) only after the user approved them on the preview.
- Build preview data only from the already-public `preview_data/` snapshot or another explicitly approved public snapshot. Never publish the NAS `data/` directory, source CSVs, backups, private reports, or migration artifacts.
- Keep preview deployment, production publication, and production Pages deployment separate. Preview authorization does not authorize changing the main repository's `docs/` or publishing to production; those still require separate explicit approval.
