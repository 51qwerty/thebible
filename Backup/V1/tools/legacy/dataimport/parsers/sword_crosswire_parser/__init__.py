"""
SWORD / Crosswire / e-Sword / STEPBible parser package.

Parsers in this package read external Bible-data source formats and yield
structured records that importers can write to the database.

Available parsers
-----------------
stepbible_parser   — STEPBible TOTHT/TNTG tab-delimited files (RECOMMENDED)
usfm_parser        — eBible.org USFM files with Strong's \w...\w* markup
sword_binary_parser — Crosswire SWORD zText/RawText binary module files
sword_osis_parser  — OSIS XML fragment parser (used by sword_binary_parser)
esword_parser      — e-Sword SQLite .bblx / .bbli database files

See IMPLEMENTATION_PLAN.md for download URLs, format specs, and migration
steps.
"""
