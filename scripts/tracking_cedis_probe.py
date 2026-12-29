"""scripts/tracking_cedis_probe.py -- PRUEBA (solo lectura) del libro «Tracking Cedis» (vista Vertical).
Entra a Tableau con usuario/clave (igual que descargar.py) y prueba, con la sesión web, si el CSV
de la vista acepta el control FECHA y si las hojas internas (xCanal, xCedis, xMarca, xFamilia) se pueden bajar.
NO imprime valores de negocio en el log (el repo es público): solo códigos HTTP, tamaños, huellas y encabezados."""
import hashlib
import os
import sys
import time

from playwright.sync_api import sync_playwright

SALIDA_DIR = os.environ.get("SALIDA_DIR", "./salida")
os.makedirs(SALIDA_DIR, exist_ok=True)
BASE = "https://bitableau.ajegroup.com/t/Cam/views/TrackingCEDIS"
URL_LOGIN = "https://bitableau.ajegroup.com/#/signin"


def iniciar_sesion(pagina):
    usuario = os.environ.get("TABLEAU_USER", "").strip()
    clave = os.environ.get("TABLEAU_PASSWORD", "")
    if not usuario or not clave:
        raise SystemExit("Faltan TABLEAU_USER / TABLEAU_PASSWORD")
    pagina.goto(URL_LOGIN, wait_until="domcontentloaded", timeout=60000)
    pagina.wait_for_timeout(5000)
    cu = next((pagina.locator(s).first for s in ["input[name='username']", "input#username", "input[type='text']"] if pagina.locator(s).count() > 0), None)
    cc = next((pagina.locator(s).first for s in ["input[name='password']", "input#password", "input[type='password']"] if pagina.locator(s).count() > 0), None)
    if cu is None or cc is None:
        raise SystemExit("sin campos de login")
    cu.fill(usuario)
    cc.fill(clave)
    cc.press("Enter")
    pagina.wait_for_timeout(10000)
    if pagina.locator("input[type='password']").count() > 0:
        raise SystemExit("login rechazado")
    print("sesion iniciada", flush=True)


def probar(ctx, etiqueta, ruta, params=None):
    url = f"{BASE}/{ruta}"
    try:
        r = ctx.request.get(url, params=params or {}, timeout=120000)
        cuerpo = r.body()
        texto = cuerpo.decode("utf-8-sig", errors="replace")
        filas = texto.count("\n")
        cab = texto.split("\n", 1)[0][:160] if r.status == 200 and "," in texto[:300] else ""
        h = hashlib.md5(cuerpo).hexdigest()[:10]
        print(f"[{etiqueta}] {ruta} {params or ''} -> HTTP {r.status} bytes={len(cuerpo)} filas~{filas} md5={h} cab={cab!r}", flush=True)
        if r.status == 200 and filas > 1:
            nombre = f"{etiqueta}.csv".replace("/", "_")
            open(os.path.join(SALIDA_DIR, nombre), "wb").write(cuerpo)
    except Exception as e:
        print(f"[{etiqueta}] {ruta} {params or ''} -> ERROR {type(e).__name__}: {str(e)[:120]}", flush=True)


with sync_playwright() as p:
    nav = p.chromium.launch(headless=True)
    ctx = nav.new_context(viewport={"width": 1500, "height": 950})
    pag = ctx.new_page()
    iniciar_sesion(pag)
    # 1) la vista Vertical como CSV, con y sin FECHA (el md5 debe cambiar si el control responde)
    probar(ctx, "base", "Vertical.csv")
    for f in ("2026-12-01", "01/12/2026", "1/12/2026", "12/1/2026", "2026-10-01"):
        probar(ctx, f"FECHA_plain_{f}", "Vertical.csv", {"FECHA": f})
        probar(ctx, f"FECHA_vf_{f}", "Vertical.csv", {"vf_FECHA": f})
    # 2) hojas internas
    for hoja in ("VerticalxCedis", "Vertical xCedis", "VerticalxMarca", "VerticalxFamilia", "VerticalxCanal"):
        probar(ctx, f"hoja_{hoja}", f"{hoja}.csv")
    # 3) otras vistas por tab para comparar
    for hoja in ("Tablero_Operativo", "Alcance_Cuota"):
        probar(ctx, f"tab_{hoja}", f"{hoja}.csv")
    nav.close()
