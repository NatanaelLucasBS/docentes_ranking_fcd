#!/usr/bin/env python3
"""
Ponto de Entrada do Sistema Web / API do Ranking dos Docentes UFRN.
Uso local:
    python3 backend/run_server.py --port 8000
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.server import build_http_server  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Servidor Web/API — Ranking dos Docentes UFRN")
    parser.add_argument("--host", default="127.0.0.1", help="Host de escuta (padrão: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Porta HTTP (padrão: 8000)")
    parser.add_argument("--db", type=Path, default=os.environ.get("SQLITE_DB_PATH"), help="Caminho do banco SQLite")
    args = parser.parse_args()

    server = build_http_server(host=args.host, port=args.port, db_path=args.db)
    print(f"Ranking dos Docentes UFRN no ar em: http://localhost:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nEncerrando servidor...")
        server.server_close()


if __name__ == "__main__":
    main()
