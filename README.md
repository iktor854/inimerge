# inimerge

Merge layered INI configs. Later files override earlier keys; first-seen section and key order is kept.

## Use

python inimerge.py base.ini local.ini --out merged.ini

Omit --out to write to stdout. Missing inputs fail unless --missing-ok is set. Use --missing-ok when an optional layer may be absent.

## Test

python -m unittest discover -s tests -t .
