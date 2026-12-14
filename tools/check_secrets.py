"""Falla si el análisis de detect-secrets (JSON por la entrada estándar) encuentra algún secreto."""

import json
import sys

report = json.load(sys.stdin)
found = {name: items for name, items in report.get("results", {}).items() if items}
if found:
    for name, items in found.items():
        for item in items:
            print(f"Posible secreto en {name}:{item['line_number']} ({item['type']})")
    sys.exit(1)
print("Sin secretos en el repositorio")
