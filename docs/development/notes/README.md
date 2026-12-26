# Development Notes

- **Owner**: Dieter (owner approval 2026-12-25)
- **Review date**: 2027-06-25

Working notes that are not yet durable documentation live in this directory. The convention is
enforced by `python3 scripts/check_doc_sprawl.py`, warning only: an expired review date
re-surfaces a note for the owner's decision and never deletes it.

The `Owner` field names the person or lane accountable for the note's content. The `Review date`
field carries the ISO-8601 date (`YYYY-MM-DD`) the note is next due for review.

A note that outgrows its purpose is promoted into `docs/development/` as a durable document, or
retired by its owner. See `docs/development/doc-sprawl-policy.md` for the full policy.
