"""Automatische Sicherung der Datenbank (Dienst `sicherung`).

Laeuft in einem eigenen Image auf Basis des `postgres`-Images, das ausser diesem Paket nichts aus
`photosort` enthaelt: Importiert werden nur Standardbibliothek, `psycopg` und das Paket selbst
(Waechter: `tests/test_sicherung_main.py::test_package_imports_only_stdlib_psycopg_and_itself`).
Die Laufzeit ist Alpines `python3`; der Code bleibt 3.12-kompatibel.
"""
