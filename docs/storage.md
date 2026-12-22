# SQLite experiment persistence

`record-run DATASET DATABASE` computes tracking and evaluation from a verified
synthetic dataset; arbitrary uploaded reports and camera streams are not accepted.
Optional flags mirror the existing tracker and accept a validated RGB model.

The schema version is stored in `PRAGMA user_version`. Runs use a SHA-256
identifier over canonical tracking and evaluation evidence (including the model
digest). Each row also stores the full tracker configuration. Frames store observed object counts and cumulative directional counts.
Events reference their corresponding frame; metrics store the selected scalar
identity and detection scores, including SQL NULL for undefined ratios.

A transaction creates the schema or inserts the entire run, never partial results.
Repeated identical runs are ignored; differing configurations are preserved.
Unknown schema versions and unversioned nonempty databases are rejected.
The database contains aggregate synthetic experiment evidence, not raw images.
It should be treated as a trusted local artifact, not a user-uploaded database.
