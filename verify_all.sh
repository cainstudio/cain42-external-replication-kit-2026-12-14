#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
echo "== BOUND-6 =="
python3 bound6/verify_bound6_offline.py
echo "== GRAM-2 =="
python3 -I gram2/verify_gram2_offline.py
echo "== SCHEMA-2 =="
python3 schema2/verify_schema2_offline.py
echo "ALL THREE VERIFIED"
