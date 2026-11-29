"""Exporte le schéma OpenAPI de l'application vers docs/openapi.json.

Usage, depuis la racine du projet (environnement virtuel activé) :
    PYTHONPATH=. python scripts/export_openapi.py

Ni PostgreSQL ni Redis ne sont nécessaires : le schéma est généré à partir des routes déclarées.
Un avertissement sur SECRET_KEY peut s'afficher : il est sans importance ici.
"""
import json
from pathlib import Path

from app.main import app

schema = app.openapi()
out = Path(__file__).resolve().parent.parent / "docs" / "openapi.json"
out.write_text(json.dumps(schema, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
print(f"[openapi] {len(schema['paths'])} chemins écrits dans {out}")
