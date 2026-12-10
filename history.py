"""Histórico de publicações + proteção contra duplicados.

Cada publicação (imediata ou agendada) regista uma linha JSON em
``data/history.jsonl`` com: data/hora (Europe/Lisbon), ficheiro, hash SHA-256
do conteúdo, plataformas, ids devolvidos pela Meta e estado (ok/falha).

Antes de publicar, o servidor calcula o hash do ficheiro e recusa publicar
de novo o mesmo conteúdo na mesma plataforma — a menos que o utilizador
passe explicitamente ``force=true``. Isto evita duplicados mesmo se o
servidor reiniciar entre a publicação e o arquivamento do ficheiro.

O ficheiro de histórico vive dentro de DATA_DIR, por isso persiste através
de reinícios do contentor (volume ./data:/data).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import logging
import os
import pathlib
from typing import Any
from zoneinfo import ZoneInfo

log = logging.getLogger("instagram-mcp")

TZ_NAME = os.getenv("SCHEDULER_TZ", "Europe/Lisbon")
try:
    TZ = ZoneInfo(TZ_NAME)
except Exception:
    TZ = ZoneInfo("Europe/Lisbon")


def history_path(data_dir: pathlib.Path) -> pathlib.Path:
    return data_dir / "history.jsonl"


def file_sha256(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def now_iso() -> str:
    return dt.datetime.now(tz=TZ).isoformat(timespec="seconds")


def load_history(data_dir: pathlib.Path, limit: int | None = None) -> list[dict[str, Any]]:
    """Lê o histórico (mais recente primeiro). Linhas corrompidas são ignoradas."""
    p = history_path(data_dir)
    if not p.is_file():
        return []
    records: list[dict[str, Any]] = []
    try:
        lines = p.read_text(encoding="utf-8").splitlines()
    except OSError as e:
        log.warning("history read failed: %s", e)
        return []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    records.reverse()
    if limit is not None:
        records = records[:limit]
    return records


def append_record(data_dir: pathlib.Path, record: dict[str, Any]) -> None:
    """Acrescenta uma entrada ao histórico. Nunca levanta exceção para o chamador."""
    try:
        p = history_path(data_dir)
        p.parent.mkdir(parents=True, exist_ok=True)
        entry = {"ts": now_iso(), **record}
        with open(p, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError as e:
        log.warning("history append failed: %s", e)


def find_duplicate(
    data_dir: pathlib.Path, sha256: str, platform: str
) -> dict[str, Any] | None:
    """Devolve a entrada anterior se este conteúdo já foi publicado nesta plataforma."""
    for rec in load_history(data_dir):
        if rec.get("sha256") != sha256:
            continue
        if not rec.get("ok"):
            continue
        platforms = rec.get("platforms") or []
        # Compatibilidade: entradas antigas podem ter "platform" singular.
        if rec.get("platform"):
            platforms = [rec["platform"]]
        if platform in platforms:
            return rec
    return None


def is_duplicate(data_dir: pathlib.Path, path: pathlib.Path, platform: str) -> tuple[bool, str | None, dict | None]:
    """(é_duplicado, hash, entrada_anterior)."""
    try:
        digest = file_sha256(path)
    except OSError:
        return False, None, None
    prev = find_duplicate(data_dir, digest, platform)
    return (prev is not None), digest, prev
