#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Leer la base de FinPlan desde la terminal, sin pedirle nada a nadie.

## Por qué existe

Cada sesión de Claude arrancaba pidiendo un token del navegador (F12,
`localStorage.getItem("finplan_token")`). Con cuatro propiedades eso es cuatro
fricciones **por sesión**, para siempre — y de ahí salieron los trece exports
irreconocibles en Downloads, que era la vuelta larga para esquivarlo.

Esto lo reemplaza: las credenciales se escriben **una vez** en
`scripts/finplan.credentials.json`, el script entra solo por `POST /auth/login`
y guarda el token en caché hasta que vence. Ninguna sesión vuelve a preguntar.

⚠️ **El archivo de credenciales no se commitea** (`.gitignore`) y **no se lee
en voz alta**: es de quien lo escribe. El script lo abre, lo usa y no lo
imprime.

## Uso

    python scripts/finplan.py AMR /scenarios/?hotel_id=AMA
    python scripts/finplan.py AMR /payroll/<scenario_id>/fte-report/
    python scripts/finplan.py --hoteles

Sale JSON crudo por stdout, para encadenar con `jq` o con python.

## El perfil manda, no la buena voluntad

Si la cuenta configurada es `viewer`, el backend contesta **403** a todo
`POST/PUT/PATCH/DELETE` — lo resuelve `_guard` (`app/perfiles.py`), una sola
dependencia que cubre las 197 rutas que escriben. Por eso este script **sólo
hace GET**: no porque se porte bien, sino porque el otro lado no deja.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

RAIZ  = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CREDS = os.path.join(RAIZ, "scripts", "finplan.credentials.json")
CACHE = os.path.join(RAIZ, "scripts", ".finplan.tokens.json")

PLANTILLA = {
    "AMR": {"api": "https://finplanamarena-backend.up.railway.app/api",
            "email": "", "password": ""},
    "CWL": {"api": "https://finplancwl-backend.up.railway.app/api",
            "email": "", "password": ""},
    "OXY": {"api": "", "email": "", "password": ""},
    "OJO": {"api": "", "email": "", "password": ""},
}


def _morir(msg: str, code: int = 1):
    print(msg, file=sys.stderr)
    sys.exit(code)


def _credenciales() -> dict:
    if not os.path.exists(CREDS):
        with open(CREDS, "w", encoding="utf-8") as fh:
            json.dump(PLANTILLA, fh, indent=2, ensure_ascii=False)
        _morir(
            f"Creé la plantilla en:\n  {CREDS}\n\n"
            "Abrila, poné correo y contraseña de cada propiedad, y volvé a correr\n"
            "esto. Las que dejes en blanco simplemente no se usan.\n\n"
            "Ese archivo NO se sube a git."
        )
    with open(CREDS, encoding="utf-8") as fh:
        return json.load(fh)


def _cache_leer() -> dict:
    try:
        with open(CACHE, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def _cache_guardar(d: dict):
    with open(CACHE, "w", encoding="utf-8") as fh:
        json.dump(d, fh)


def _pedir(url: str, datos: bytes | None = None, token: str | None = None,
           metodo: str = "GET") -> dict:
    req = urllib.request.Request(url, data=datos, method=metodo)
    req.add_header("Accept", "application/json")
    if datos is not None:
        req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        cuerpo = e.read().decode("utf-8", "replace")[:500]
        raise SystemExit(f"HTTP {e.code} en {url}\n{cuerpo}")


def token_de(sigla: str) -> tuple[str, str]:
    """Devuelve (base_api, token). Entra sólo si el token en caché ya venció.

    El margen de 5 minutos evita el caso feo: un token que pasa la validación
    acá y vence en pleno viaje, dando un 401 que parece un problema de permisos
    y no de reloj.
    """
    cfg = _credenciales().get(sigla.upper())
    if not cfg:
        _morir(f"No conozco la sigla {sigla!r}. Hay: {', '.join(PLANTILLA)}")
    if not cfg.get("api"):
        _morir(f"{sigla}: falta la URL del backend en {CREDS}")
    if not cfg.get("email") or not cfg.get("password"):
        _morir(f"{sigla}: faltan correo/contraseña en {CREDS}")

    base = cfg["api"].rstrip("/")
    cache = _cache_leer()
    guardado = cache.get(sigla.upper())
    if guardado and guardado.get("exp", 0) > time.time() + 300:
        return base, guardado["token"]

    cuerpo = json.dumps({"email": cfg["email"], "password": cfg["password"]}).encode()
    r = _pedir(f"{base}/auth/login", datos=cuerpo, metodo="POST")
    tok = r.get("access_token") or r.get("token")
    if not tok:
        _morir(f"{sigla}: el login no devolvió token. Respuesta: {list(r)}")
    # TOKEN_TTL del backend son 7 días (`app/auth.py`); guardamos 6 para no
    # confiar en que los relojes coincidan.
    cache[sigla.upper()] = {"token": tok, "exp": time.time() + 6 * 24 * 3600}
    _cache_guardar(cache)
    return base, tok


def get(sigla: str, ruta: str) -> dict:
    base, tok = token_de(sigla)
    if not ruta.startswith("/"):
        ruta = "/" + ruta
    return _pedir(base + ruta, token=tok)


def main(argv: list[str]) -> int:
    if len(argv) >= 1 and argv[0] in ("--hoteles", "-l"):
        cfg = _credenciales()
        for k, v in cfg.items():
            listo = "✓" if (v.get("api") and v.get("email") and v.get("password")) else "—"
            print(f"{listo} {k:4s} {v.get('api') or '(sin URL)'}")
        return 0
    if len(argv) < 2:
        print(__doc__.split("## Uso")[1].split("Sale JSON")[0].strip())
        return 2
    sigla, ruta = argv[0], argv[1]
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(json.dumps(get(sigla, ruta), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
