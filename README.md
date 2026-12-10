# Observador

Source-only snapshot of the `Municipalidad de San Jose` project.

- `streamlit_app/`: dashboard source, including local changes present at export.
- `observador/`: additional application and pipeline source.
- `src/` and `sql/`: extraction, transformation, loading and schema definitions.
- `docs/` and the root guides: existing project documentation.
- `solutions/`: existing unpacked Power Automate solution files.

See [the documentation index](00_README.md) and
[the dashboard README](streamlit_app/README.md) for the original project guides.

## Snapshot boundaries

This private repository is a new snapshot, not a transfer of the nested
dashboard repository's Git history. The original folder, nested repository,
remotes and uncommitted changes were left unchanged.

Credentials, environment files, datasets, databases, archives, logs, virtual
environments, temporary files and generated UX-validation screenshots/results
are excluded. Runtime datasets must be restored separately before the
dashboard can run; this upload does not deploy or refresh the application.

Embedded password literals were removed from this upload copy only. Affected
utility scripts now require `DB_PASSWORD`, `DB_URL` or `POSTGRES_PASSWORD`
in the process environment, according to their connection setup, and fail
explicitly if a required value is missing. Documentation uses password placeholders.
Other existing application configuration still follows its original guides.
Supply credentials securely; never commit them.
