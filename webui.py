"""Interface web simples (Português) para gerir Stories e publicações.

Corre no mesmo processo do servidor MCP (thread separada), por isso vê a
mesma fila de agendamento. Só usa a biblioteca padrão do Python — sem
dependências novas. Liga em UI_HOST:UI_PORT (omissão 0.0.0.0:3225).

Segurança: se UI_TOKEN estiver definido no .env, cada pedido precisa do
cabeçalho `X-UI-Token: <token>` ou do parâmetro `?token=<token>`.
Recomendado: só expor atrás de reverse proxy com HTTPS (ver GUIA_PT.md).
"""

from __future__ import annotations

import asyncio
import html
import logging
import mimetypes
import os
import pathlib
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

import history as history_mod
import local_files
import scheduler

log = logging.getLogger("instagram-mcp-webui")

UI_TOKEN = os.getenv("UI_TOKEN", "")


def _data_dir() -> pathlib.Path:
    """Pasta de dados (a mesma que o servidor MCP usa)."""
    srv = sys.modules.get("__main__")
    if srv is not None and hasattr(srv, "DATA_DIR"):
        return pathlib.Path(srv.DATA_DIR)
    return pathlib.Path(os.getenv("DATA_DIR", "/data"))


def _srv():
    """Devolve o módulo do servidor (funciona com `python server.py` e com testes)."""
    main = sys.modules.get("__main__")
    if main is not None and hasattr(main, "post_local_story_dual"):
        return main
    import server  # noqa: PLC0415

    return server


def _esc(x: object) -> str:
    return html.escape(str(x), quote=True)


def _page(title: str, body: str) -> bytes:
    return f"""<!doctype html>
<html lang="pt"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(title)} — Social MCP</title>
<style>
body{{font-family:system-ui,sans-serif;max-width:900px;margin:2rem auto;padding:0 1rem;color:#222}}
h1{{font-size:1.4rem}} h2{{font-size:1.1rem;margin-top:2rem;border-bottom:1px solid #ddd;padding-bottom:.3rem}}
table{{border-collapse:collapse;width:100%}} td,th{{border:1px solid #ddd;padding:.4rem .5rem;text-align:left;font-size:.9rem}}
img.thumb{{max-width:90px;max-height:90px;border-radius:6px}}
button{{cursor:pointer}} .ok{{color:#137333}} .err{{color:#b3261e}}
form.inline{{display:inline}} input,select,textarea{{margin:.2rem 0}}
</style></head><body>
<h1>Social MCP — Stories Instagram + Facebook</h1>
<p>Fuso horário: <b>{_esc(scheduler.TZ_NAME)}</b>. Pasta de entrada: <code>data/images/</code></p>
{body}
</body></html>""".encode("utf-8")


def _dashboard(msg: str = "", err: str = "", prefix: str = "/") -> bytes:
    """prefix = caminho onde a UI está montada (ex.: "/ui/" atrás de proxy)."""
    P = prefix
    banner = ""
    if msg:
        banner += f'<p class="ok">{_esc(msg)}</p>'
    if err:
        banner += f'<p class="err">{_esc(err)}</p>'

    images = local_files.list_media(_data_dir())
    rows = ""
    for it in images:
        name = _esc(it["name"])
        thumb = ""
        if it["kind"] == "image":
            thumb = f'<img class="thumb" src="{P}preview/{name}" alt="">'
        rows += f"""<tr><td>{thumb}</td><td>{name}<br><small>{it['size_bytes']} bytes · {it['kind']}</small></td>
<td>
<form class="inline" method="post" action="{P}publish">
<input type="hidden" name="filename" value="{name}">
<select name="kind"><option value="story_dual">Story IG+FB</option><option value="story_ig">Story IG</option><option value="story_fb">Story FB</option><option value="photo_dual">Foto IG+FB</option></select>
<button>Publicar agora</button></form>
<form class="inline" method="post" action="{P}schedule">
<input type="hidden" name="filename" value="{name}">
<input type="datetime-local" name="when" required>
<select name="kind"><option value="story_dual">Story IG+FB</option><option value="story_ig">Story IG</option><option value="story_fb">Story FB</option><option value="photo_dual">Foto IG+FB</option></select>
<button>Agendar</button></form>
</td></tr>"""
    if not rows:
        rows = '<tr><td colspan="3">Pasta vazia. Faça upload abaixo ou copie ficheiros para <code>data/images/</code>.</td></tr>'

    try:
        jobs = scheduler.get().get_jobs()
    except Exception:
        jobs = []
    jrows = ""
    for j in sorted(jobs, key=lambda x: x.next_run_time or x.id):
        nrt = j.next_run_time.isoformat() if j.next_run_time else "?"
        kw = (j.kwargs or {}).get("kwargs") or {}
        tgt = (j.kwargs or {}).get("target") or "?"
        jrows += f"""<tr><td>{_esc(nrt)}</td><td>{_esc(tgt)}</td><td>{_esc(kw.get('filename') or kw.get('filenames') or '')}<br><small>{_esc(kw.get('caption') or '')}</small></td>
<td><form class="inline" method="post" action="{P}reschedule">
<input type="hidden" name="job_id" value="{_esc(j.id)}">
<input type="datetime-local" name="when" required><button>Reagendar</button></form>
<form class="inline" method="post" action="{P}cancel">
<input type="hidden" name="job_id" value="{_esc(j.id)}"><button>Cancelar</button></form></td></tr>"""
    if not jrows:
        jrows = '<tr><td colspan="4">Nada agendado.</td></tr>'

    hist = history_mod.load_history(_data_dir(), limit=20)
    hrows = ""
    for h in hist:
        hrows += f"<tr><td>{_esc(h.get('ts',''))}</td><td>{_esc(h.get('filename',''))}</td><td>{_esc(','.join(h.get('platforms') or []))}</td><td>{'✅' if h.get('ok') else '❌'}</td></tr>"
    if not hrows:
        hrows = '<tr><td colspan="4">Sem publicações registadas.</td></tr>'

    body = banner + f"""
<h2>📥 Pasta de entrada (data/images/)</h2>
<table><tr><th>Pré-visualização</th><th>Ficheiro</th><th>Ações</th></tr>{rows}</table>

<h2>⬆️ Carregar foto ou vídeo</h2>
<form method="post" action="{P}upload" enctype="multipart/form-data">
<input type="file" name="file" required accept="image/*,video/*"><button>Carregar</button></form>

<h2>🗓️ Agendadas ({len(jobs)})</h2>
<table><tr><th>Quando (Lisboa)</th><th>Tipo</th><th>Conteúdo</th><th>Ações</th></tr>{jrows}</table>

<h2>🕘 Histórico recente</h2>
<table><tr><th>Data/hora</th><th>Ficheiro</th><th>Plataformas</th><th>Estado</th></tr>{hrows}</table>
<p><small>Música nas Stories: a API oficial não permite escolher música da biblioteca.
Monte o vídeo já com áudio e publique-o como Story de vídeo. Ver GUIA_PT.md.</small></p>
"""
    return _page("Gestão de Stories", body)


class _UploadedFile:
    """Ficheiro recebido num formulário multipart (subconjunto mínimo)."""

    def __init__(self, filename: str, data: bytes):
        self.filename = filename
        self.file = __import__("io").BytesIO(data)
        self.value = data


def _parse_multipart(ctype: str, raw: bytes) -> dict[str, object]:
    """Parser multipart/form-data mínimo (sem a biblioteca `cgi`, removida no 3.13)."""
    marker = "boundary="
    if marker not in ctype:
        raise ValueError("multipart sem boundary")
    boundary = ctype.split(marker, 1)[1].strip().strip('"')
    sep = b"--" + boundary.encode()
    out: dict[str, object] = {}
    for part in raw.split(sep):
        if not part or part in (b"--\r\n", b"--", b"\r\n"):
            continue
        part = part.lstrip(b"\r\n")
        if b"\r\n\r\n" not in part:
            continue
        head, body = part.split(b"\r\n\r\n", 1)
        body = body[:-2] if body.endswith(b"\r\n") else body
        name = None
        filename = None
        for line in head.decode("utf-8", "replace").split("\r\n"):
            if not line.lower().startswith("content-disposition:"):
                continue
            for token in line.split(";")[1:]:
                token = token.strip()
                if token.startswith("name="):
                    name = token[5:].strip().strip('"')
                elif token.startswith("filename="):
                    filename = token[9:].strip().strip('"')
        if not name:
            continue
        out[name] = _UploadedFile(filename, body) if filename else body.decode("utf-8", "replace")
    return out


class Handler(BaseHTTPRequestHandler):
    server_version = "SocialMCP-UI/1.0"

    def log_message(self, fmt, *args):  # noqa: A003
        log.info("webui %s", fmt % args)

    def _authorized(self) -> bool:
        if not UI_TOKEN:
            return True
        if self.headers.get("X-UI-Token") == UI_TOKEN:
            return True
        qs = parse_qs(urlparse(self.path).query)
        return qs.get("token", [""])[0] == UI_TOKEN

    def _send(self, code: int, body: bytes, ctype: str = "text/html; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _form(self) -> dict[str, str]:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        ctype = self.headers.get("Content-Type", "")
        if "multipart/form-data" in ctype:
            return _parse_multipart(ctype, raw)
        qs = parse_qs(raw.decode("utf-8", "replace"))
        return {k: v[0] for k, v in qs.items()}

    def _norm_path(self) -> str:
        """Aceita a UI montada em / (direto) ou em /ui (atrás de proxy com handle_path)."""
        path = urlparse(self.path).path
        for base in ("/ui", "/ui/"):
            if path == base or path.startswith(base + "/"):
                path = path[len(base):] or "/"
                self._prefix = "/ui/"
                return path
        self._prefix = "/"
        return path

    def do_GET(self):  # noqa: N802
        if not self._authorized():
            return self._send(401, "Token em falta ou inválido (X-UI-Token).".encode("utf-8"))
        path = self._norm_path()
        if path == "/":
            return self._send(200, _dashboard(prefix=self._prefix))
        if path.startswith("/preview/"):
            name = unquote(path[len("/preview/"):])
            try:
                src = local_files.resolve_image(_data_dir(), name)
            except Exception:
                return self._send(404, "sem pré-visualização".encode("utf-8"))
            data = src.read_bytes()
            ctype = mimetypes.guess_type(name)[0] or "image/jpeg"
            return self._send(200, data, ctype)
        return self._send(404, "não encontrado".encode("utf-8"))

    def do_POST(self):  # noqa: N802
        if not self._authorized():
            return self._send(401, "Token em falta ou inválido (X-UI-Token).".encode("utf-8"))
        path = self._norm_path()
        try:
            form = self._form()
        except Exception as e:
            return self._send(400, _dashboard(prefix=self._prefix, err=f"Formulário inválido: {e}"))

        if path == "/upload":
            f = form.get("file")
            if f is None or not getattr(f, "filename", None):
                return self._send(400, _dashboard(prefix=self._prefix, err="Nenhum ficheiro enviado."))
            name = pathlib.Path(f.filename).name
            if not name or name.startswith("."):
                return self._send(400, _dashboard(prefix=self._prefix, err="Nome de ficheiro inválido."))
            dest_dir = local_files.images_dir(_data_dir())
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest = dest_dir / name
            if dest.exists():
                return self._send(400, _dashboard(prefix=self._prefix, err=f"Já existe um ficheiro com o nome {name}."))
            try:
                with open(dest, "wb") as fh:
                    fh.write(f.file.read())
            except OSError as e:
                return self._send(500, _dashboard(prefix=self._prefix, err=f"Falha ao guardar: {e}"))
            return self._send(200, _dashboard(prefix=self._prefix, msg=f"Carregado: {name}"))

        if path == "/cancel":
            job_id = str(form.get("job_id", ""))
            try:
                scheduler.get().remove_job(job_id)
                return self._send(200, _dashboard(prefix=self._prefix, msg=f"Agendamento cancelado: {job_id}"))
            except Exception as e:
                return self._send(400, _dashboard(prefix=self._prefix, err=str(e)))

        if path == "/reschedule":
            job_id = str(form.get("job_id", ""))
            when = str(form.get("when", ""))
            try:
                run_at = scheduler.parse_when(when)
            except ValueError as e:
                return self._send(400, _dashboard(prefix=self._prefix, err=str(e)))
            sched = scheduler.get()
            j = sched.get_job(job_id)
            if j is None:
                return self._send(400, _dashboard(prefix=self._prefix, err="Agendamento não encontrado."))
            target = (j.kwargs or {}).get("target")
            kw = dict((j.kwargs or {}).get("kwargs") or {})
            sched.remove_job(job_id)
            sched.add_job(scheduler.run_async_job, trigger="date", run_date=run_at,
                          kwargs={"target": target, "kwargs": kw}, replace_existing=False)
            return self._send(200, _dashboard(prefix=self._prefix, msg=f"Reagendado para {run_at.isoformat()}"))

        if path in ("/publish", "/schedule"):
            filename = str(form.get("filename", ""))
            kind = str(form.get("kind", "story_dual"))
            srv = _srv()
            if path == "/publish":
                if kind == "story_dual":
                    coro = srv.post_local_story_dual(filename)
                elif kind == "story_ig":
                    coro = srv.post_instagram_local_story(filename)
                elif kind == "story_fb":
                    coro = srv.post_facebook_local_story(filename)
                elif kind == "photo_dual":
                    coro = srv.post_local_photo_dual(filename)
                else:
                    return self._send(400, _dashboard(prefix=self._prefix, err="Tipo desconhecido."))
                try:
                    res = asyncio.run(coro)
                except Exception as e:
                    return self._send(500, _dashboard(prefix=self._prefix, err=f"Erro ao publicar: {e}"))
                if res.get("ok"):
                    return self._send(200, _dashboard(prefix=self._prefix, msg=f"Publicado: {filename}"))
                return self._send(400, _dashboard(prefix=self._prefix, err=f"Falha: {res.get('error') or res.get('detail') or res}"))
            when = str(form.get("when", ""))
            targets = {
                "story_dual": ("story_dual", {"filename": filename}),
                "story_ig": ("instagram_story", {"filename": filename}),
                "story_fb": ("facebook_story", {"filename": filename}),
                "photo_dual": ("cross_photo", {"filename": filename, "caption": "", "alt_text": "",
                                                "also_story_ig": True, "also_story_fb": True}),
            }
            if kind not in targets:
                return self._send(400, _dashboard(prefix=self._prefix, err="Tipo desconhecido."))
            target, kw = targets[kind]
            res = srv._schedule(target, when, [filename], kw)
            if res.get("ok"):
                return self._send(200, _dashboard(prefix=self._prefix, msg=f"Agendado para {res['scheduled_for']}"))
            return self._send(400, _dashboard(prefix=self._prefix, err=f"Falha ao agendar: {res.get('error') or res.get('detail') or res}"))

        return self._send(404, "não encontrado".encode("utf-8"))


def serve(host: str = "0.0.0.0", port: int = 3225) -> None:
    httpd = ThreadingHTTPServer((host, port), Handler)
    log.info("webui listening on %s:%d", host, port)
    httpd.serve_forever()
