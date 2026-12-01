"""
Servidor HTTP Multithread Integrado (REST API + Frontend Web/Mobile PWA) — Fase 4.
Zero dependências externas pesadas: roda identicamente em máquina local, container Docker
ou dentro de uma célula do Google Colab (`serve_kernel_port_as_window` / `iframe`).
"""

from __future__ import annotations

import json
import logging
import math
import mimetypes
import sqlite3
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from backend.app.repository import RankingRepository

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_PUBLIC_DIR = PROJECT_ROOT / "frontend" / "public"


def create_request_handler(repo: RankingRepository, static_dir: Path = FRONTEND_PUBLIC_DIR):
    class RankingHTTPHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            # Log silencioso e limpo para não poluir células do Google Colab
            return

        def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(body)

        def _serve_static(self, rel_path: str) -> None:
            root = static_dir.resolve()
            target = (root / (rel_path.lstrip("/") or "index.html")).resolve()
            if not target.is_relative_to(root) or not target.is_file():
                self._send_json({"error": "Arquivo não encontrado"}, HTTPStatus.NOT_FOUND)
                return

            content = target.read_bytes()
            mime, _ = mimetypes.guess_type(str(target))
            ctype = mime or "application/octet-stream"
            if ctype.startswith("text/") or ctype in {"application/javascript", "application/json"}:
                ctype += "; charset=utf-8"

            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(content)

        def do_GET(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path.rstrip("/") or "/"
            qs = urllib.parse.parse_qs(parsed.query)

            def _param(name: str, default: str = "") -> str:
                vals = qs.get(name)
                return vals[0] if vals else default

            try:
                if path == "/api/v1/health":
                    self._send_json({"status": "ok", **repo.get_overview_summary()})
                    return

                if path == "/api/v1/filters":
                    self._send_json(repo.get_filter_options())
                    return

                if path == "/api/v1/ranking":
                    uid_str = _param("id_unidade")
                    stars_str = _param("min_stars")
                    try:
                        unidade = int(uid_str) if uid_str.isdigit() else None
                        min_stars = float(stars_str) if stars_str else None
                        if min_stars is not None and not math.isfinite(min_stars):
                            raise ValueError("min_stars inválido")
                        page = int(_param("page", "1"))
                        page_size = int(_param("page_size", "25"))
                    except ValueError:
                        self._send_json({"error": "Parâmetros de consulta inválidos."}, HTTPStatus.BAD_REQUEST)
                        return
                    data = repo.query_ranking(
                        dimension=_param("dimension", "geral"),
                        q=_param("q", ""),
                        centro=_param("centro", ""),
                        id_unidade=unidade,
                        regime=_param("regime", ""),
                        min_stars=min_stars,
                        page=page,
                        page_size=page_size,
                    )
                    self._send_json(data)
                    return

                if path.startswith("/api/v1/docentes/"):
                    sid_part = path.split("/api/v1/docentes/", 1)[1]
                    if not sid_part.isdigit():
                        self._send_json({"error": "id_servidor inválido"}, HTTPStatus.BAD_REQUEST)
                        return
                    dossier = repo.get_docente_dossier(int(sid_part))
                    if dossier is None:
                        self._send_json({"error": "Docente não encontrado no Ranking"}, HTTPStatus.NOT_FOUND)
                        return
                    self._send_json(dossier)
                    return

                if path == "/api/v1/centros":
                    self._send_json({"items": repo.get_centers_ranking()})
                    return

                if path == "/api/v1/comparar":
                    raw_ids = _param("ids", "")
                    ids = [int(x.strip()) for x in raw_ids.split(",") if x.strip().isdigit()]
                    self._send_json({"items": repo.compare_docentes(ids)})
                    return

                if path == "/api/v1/metodologia":
                    self._send_json(repo.get_methodology_info())
                    return

                if path.startswith("/api/"):
                    self._send_json({"error": f"Rota não encontrada: {path}"}, HTTPStatus.NOT_FOUND)
                    return

                self._serve_static(parsed.path)
            except (FileNotFoundError, sqlite3.OperationalError):
                self._send_json({"error": "Base do ranking indisponível."}, HTTPStatus.SERVICE_UNAVAILABLE)
            except Exception:
                logging.getLogger(__name__).exception("Falha ao atender solicitação do ranking")
                self._send_json({"error": "Erro interno do servidor."}, HTTPStatus.INTERNAL_SERVER_ERROR)

    return RankingHTTPHandler


def build_http_server(host: str = "0.0.0.0", port: int = 8000, db_path: Path | None = None) -> ThreadingHTTPServer:
    repo = RankingRepository(db_path=db_path)
    handler_cls = create_request_handler(repo)
    ThreadingHTTPServer.allow_reuse_address = True
    return ThreadingHTTPServer((host, port), handler_cls)
