"""scripts/tracking_cedis_explorar.py -- EXPLORACIÓN de la UI del tablero «Vertical» (Tracking Cedis).
Abre el tablero, localiza el control FECHA, lista sus opciones, intenta cambiar de mes y mira el menú Descargar.
Deja capturas en salida/. En el log NO se imprimen valores de negocio (repo público)."""
import os
import re
import time

from playwright.sync_api import sync_playwright

SALIDA_DIR = os.environ.get("SALIDA_DIR", "./salida")
os.makedirs(SALIDA_DIR, exist_ok=True)
URL_LOGIN = "https://bitableau.ajegroup.com/#/signin"
URL_VISTA = "https://bitableau.ajegroup.com/#/site/Cam/views/TrackingCEDIS/Vertical?:iid=1"
MES = os.environ.get("MES_FECHA", "1/12/2026")
RE_FECHA = re.compile(r"^\d{1,2}/\d{1,2}/\d{4}$")


def login(pagina):
    u = os.environ["TABLEAU_USER"].strip(); c = os.environ["TABLEAU_PASSWORD"]
    pagina.goto(URL_LOGIN, wait_until="domcontentloaded", timeout=60000); pagina.wait_for_timeout(5000)
    cu = next((pagina.locator(s).first for s in ["input[name='username']", "input#username", "input[type='text']"] if pagina.locator(s).count() > 0), None)
    cc = next((pagina.locator(s).first for s in ["input[name='password']", "input#password", "input[type='password']"] if pagina.locator(s).count() > 0), None)
    cu.fill(u); cc.fill(c); cc.press("Enter"); pagina.wait_for_timeout(10000)
    if pagina.locator("input[type='password']").count() > 0:
        raise SystemExit("login rechazado")
    print("sesion iniciada", flush=True)


def shot(pagina, nombre):
    try:
        pagina.screenshot(path=os.path.join(SALIDA_DIR, nombre + ".png"))
    except Exception as e:
        print("captura fallo", nombre, e, flush=True)


def frame_con_fecha(pagina, intentos=18):
    for i in range(intentos):
        time.sleep(10)
        for f in pagina.frames:
            try:
                if f.get_by_text(RE_FECHA).count() > 0:
                    print(f"frame con FECHA encontrado tras {(i+1)*10}s (frames={len(pagina.frames)})", flush=True)
                    return f
            except Exception:
                pass
        print(f"{(i+1)*10}s sin control FECHA aun (frames={len(pagina.frames)})", flush=True)
    return None


with sync_playwright() as p:
    nav = p.chromium.launch(headless=True)
    ctx = nav.new_context(viewport={"width": 1900, "height": 1000}, accept_downloads=True)
    pag = ctx.new_page()
    login(pag)
    pag.goto(URL_VISTA, wait_until="domcontentloaded", timeout=90000)
    fr = frame_con_fecha(pag)
    shot(pag, "01_vista")
    if fr is None:
        print("NO se encontro el control FECHA", flush=True)
        raise SystemExit(1)
    fechas = fr.get_by_text(RE_FECHA)
    print("elementos con texto-fecha:", fechas.count(), flush=True)
    for i in range(min(fechas.count(), 6)):
        try:
            b = fechas.nth(i).bounding_box()
            print(f"  fecha[{i}] texto={fechas.nth(i).inner_text()!r} caja={b and {k: round(v) for k, v in b.items()}}", flush=True)
        except Exception as e:
            print("  fecha[%d] sin caja: %s" % (i, e), flush=True)
    # abrir el control
    try:
        fechas.first.click(timeout=15000)
    except Exception as e:
        print("click normal fallo, forzando:", type(e).__name__, flush=True)
        fechas.first.click(force=True)
    time.sleep(3)
    shot(pag, "02_control_abierto")
    # que opciones hay
    opciones = []
    for scope in [fr] + [f for f in pag.frames if f is not fr] + [pag]:
        try:
            loc = scope.locator("[role=option], .tabMenuItem, .facetOverflow, .CategoricalFilterOption, li, label")
            n = loc.count()
            for k in range(min(n, 80)):
                try:
                    t = loc.nth(k).inner_text(timeout=1500).strip()
                except Exception:
                    continue
                if RE_FECHA.match(t) or t in ("(Todo)", "Aplicar", "Cancelar", "Todo", "All"):
                    opciones.append(t)
        except Exception:
            pass
    print("opciones visibles:", opciones[:60], flush=True)
    # intentar elegir MES
    elegido = False
    for scope in [fr] + [f for f in pag.frames if f is not fr] + [pag]:
        try:
            cand = scope.get_by_text(MES, exact=True)
            if cand.count() > 0:
                cand.last.click(timeout=8000)
                elegido = True
                print(f"click en opcion {MES}", flush=True)
                break
        except Exception as e:
            print("intento de elegir fallo:", type(e).__name__, flush=True)
    time.sleep(2)
    shot(pag, "03_mes_elegido")
    for scope in [fr, pag]:
        try:
            b = scope.get_by_text("Aplicar", exact=True)
            if b.count() > 0:
                b.first.click(timeout=8000); print("click Aplicar", flush=True); break
        except Exception:
            pass
    time.sleep(8)
    shot(pag, "04_tras_aplicar")
    # titulo del tablero tras el cambio
    try:
        for f in pag.frames:
            t = f.get_by_text(re.compile(r"al cierre", re.I))
            if t.count() > 0:
                print("titulo:", t.first.inner_text()[:80], flush=True); break
    except Exception:
        pass
    # menu Descargar (barra superior)
    try:
        d = pag.get_by_text(re.compile(r"^(Descargar|Download)$"))
        print("botones Descargar:", d.count(), flush=True)
        d.first.click(timeout=10000)
        time.sleep(3)
        shot(pag, "05_menu_descargar")
        items = pag.locator("[role=menuitem], .tab-dialog button, button, a")
        textos = []
        for k in range(min(items.count(), 80)):
            try:
                t = items.nth(k).inner_text(timeout=1000).strip()
                if t and len(t) < 40:
                    textos.append(t)
            except Exception:
                pass
        print("items del menu:", sorted(set(textos))[:60], flush=True)
    except Exception as e:
        print("menu descargar fallo:", type(e).__name__, str(e)[:120], flush=True)
    nav.close()
