"""Banco do lado da nuvem: guarda as mensagens recebidas e responde às consultas do dashboard.

SQLite em modo WAL (um escritor = ingestão, vários leitores = dashboard). Para produção, o mesmo
esquema migra direto para PostgreSQL/TimescaleDB.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path

import pandas as pd

from .mensagens import decodificar_planta

ESQUEMA = """
CREATE TABLE IF NOT EXISTS pontos (loja TEXT, sessao INTEGER, ts REAL, track_id INTEGER,
                                   x_m REAL, y_m REAL, n_cameras INTEGER);
CREATE INDEX IF NOT EXISTS idx_pontos ON pontos (loja, ts);
CREATE TABLE IF NOT EXISTS instantes (loja TEXT, sessao INTEGER, ts REAL, n_pessoas INTEGER,
                                      n_det INTEGER, n_cams INTEGER, lat_ms REAL);
CREATE INDEX IF NOT EXISTS idx_instantes ON instantes (loja, ts);
CREATE TABLE IF NOT EXISTS status (loja TEXT, ts REAL, dados TEXT);
CREATE TABLE IF NOT EXISTS cenas (loja TEXT PRIMARY KEY, ts REAL, dados TEXT);
"""


class Banco:
    def __init__(self, caminho: str | Path):
        Path(caminho).parent.mkdir(parents=True, exist_ok=True)
        self._con = sqlite3.connect(str(caminho), check_same_thread=False, timeout=30)
        self._con.execute("PRAGMA journal_mode=WAL")
        self._con.executescript(ESQUEMA)
        self._lock = threading.Lock()

    # --- escrita (ingestão) -------------------------------------------------------------
    def registrar(self, payload: dict):
        tipo, loja = payload.get("tipo"), payload.get("loja")
        with self._lock, self._con:
            if tipo == "instante":
                s, ts = payload["sessao"], payload["ts"]
                self._con.executemany(
                    "INSERT INTO pontos VALUES (?,?,?,?,?,?,?)",
                    [(loja, s, ts, tid, x, y, n) for tid, x, y, n in payload["p"]])
                self._con.execute("INSERT INTO instantes VALUES (?,?,?,?,?,?,?)",
                                  (loja, s, ts, len(payload["p"]), payload.get("n_det"),
                                   len(payload.get("cams", [])), payload.get("lat_ms")))
            elif tipo == "status":
                self._con.execute("INSERT INTO status VALUES (?,?,?)", (loja, payload["ts"], json.dumps(payload)))
            elif tipo == "cena":
                self._con.execute("INSERT OR REPLACE INTO cenas VALUES (?,?,?)",
                                  (loja, payload["ts"], json.dumps(payload)))

    # --- leitura (dashboard) ------------------------------------------------------------
    def _df(self, sql, params=()):
        with self._lock:
            return pd.read_sql_query(sql, self._con, params=params)

    def lojas(self) -> list[str]:
        return self._df("SELECT DISTINCT loja FROM instantes UNION SELECT loja FROM cenas").loja.tolist()

    def intervalo(self, loja) -> tuple[float | None, float | None]:
        r = self._df("SELECT MIN(ts) a, MAX(ts) b FROM instantes WHERE loja = ?", (loja,)).iloc[0]
        return r.a, r.b

    def cena(self, loja) -> dict | None:
        df = self._df("SELECT dados FROM cenas WHERE loja = ?", (loja,))
        if df.empty:
            return None
        d = json.loads(df.dados.iloc[0])
        d["planta"] = decodificar_planta(d.pop("planta_jpg_b64", None))
        return d

    def pontos(self, loja, t0=None, t1=None) -> pd.DataFrame:
        df = self._df("SELECT sessao, ts, track_id, x_m, y_m, n_cameras FROM pontos "
                      "WHERE loja = ? AND ts >= ? AND ts <= ? ORDER BY ts",
                      (loja, t0 if t0 is not None else -1e18, t1 if t1 is not None else 1e18))
        # IDs únicos entre reinícios do processador
        df["track_id"] = df.sessao.astype(str) + "-" + df.track_id.astype(str)
        return df.drop(columns="sessao")

    def instantes(self, loja, t0=None, t1=None) -> pd.DataFrame:
        return self._df("SELECT ts, n_pessoas, n_det, n_cams, lat_ms FROM instantes "
                        "WHERE loja = ? AND ts >= ? AND ts <= ? ORDER BY ts",
                        (loja, t0 if t0 is not None else -1e18, t1 if t1 is not None else 1e18))

    def ultimo_status(self, loja) -> dict | None:
        df = self._df("SELECT dados FROM status WHERE loja = ? ORDER BY ts DESC LIMIT 1", (loja,))
        return None if df.empty else json.loads(df.dados.iloc[0])
