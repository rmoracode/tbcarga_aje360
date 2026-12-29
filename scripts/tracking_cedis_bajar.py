"""scripts/tracking_cedis_bajar.py -- baja, por mes y por tabla, el tablero «Vertical» de Tracking Cedis
(Vertical xCanal / xCedis / xMarca / xFamilia) con Playwright: elige el mes en el control FECHA, selecciona la
hoja y usa Download > Crosstab > CSV. Deja los CSV y capturas en salida/. Log sin valores de negocio (repo público).
Variables: MESES="1/09/2026,1/10/2026" (como los muestra el control), HOJAS="Vertical xCanal,Vertical xCedis,..."."""
import os
import re
import time

from playwright.sync_api import sync_playwright

SALIDA_DIR = os.environ.get("SALIDA_DIR", "./salida")
os.makedirs(SALIDA_DIR, exist_ok=True)
URL_LOGIN = "https://bitableau.ajegroup.com/#/signin"
URL_VISTA = "https://bitableau.ajegroup.com/#/site/Cam/views/TrackingCEDIS/Vertical?:iid=1"
MESES = [m.strip() for m in os.environ.get("MESES", "1/12/2026").split(",") if m.strip()]
HOJAS = [h.strip() for h in os.environ.get("HOJAS", "Vertical xCedis").split(",") if h.strip()]
ORIGEN = os.environ.get("ORIGEN", "SELL IN")
RE_FECHA = re.compile(r"^\d{1,2}/\d{1,2}/\d{4}$")
DEBUG = os.environ.get("DEBUG_CAPTURAS", "1") == "1"


def log(*a):
    print(*a, flush=True)


def shot(pag, nombre):
    if DEBUG:
        try:
            pag.screenshot(path=os.path.join(SALIDA_DIR, nombre + ".png"))
        except Exception as e:
            log("captura fallo", nombre, e)


def login(pag):
    u = os.environ["TABLEAU_USER"].strip(); c = os.environ["TABLEAU_PASSWORD"]
    pag.goto(URL_LOGIN, wait_until="domcontentloaded", timeout=60000); pag.wait_for_timeout(5000)
    cu = next((pag.locator(s).first for s in ["input[name='username']", "input#username", "input[type='text']"] if pag.locator(s).count() > 0), None)
    cc = next((pag.locator(s).first for s in ["input[name='password']", "input#password", "input[type='password']"] if pag.locator(s).count() > 0), None)
    cu.fill(u); cc.fill(c); cc.press("Enter"); pag.wait_for_timeout(10000)
    if pag.locator("input[type='password']").count() > 0:
        raise SystemExit("login rechazado")
    log("sesion iniciada")


def todos_los_scopes(pag):
    return list(pag.frames) + [pag]


def frame_viz(pag, intentos=18):
    for i in range(intentos):
        time.sleep(10)
        for f in pag.frames:
            try:
                if f.get_by_text(RE_FECHA).count() > 0:
                    log(f"viz lista tras {(i+1)*10}s")
                    return f
            except Exception:
                pass
    return None


def elegir_en_control(pag, fr, etiqueta_actual_re, valor, nombre):
    """Abre el desplegable cuyo valor actual coincide con la regex y elige `valor` (texto exacto)."""
    actual = fr.get_by_text(etiqueta_actual_re).first
    txt = actual.inner_text().strip()
    if txt == valor:
        log(f"{nombre}: ya estaba en {valor}")
        return True
    try:
        actual.click(timeout=15000)
    except Exception:
        actual.click(force=True)
    time.sleep(2)
    for scope in todos_los_scopes(pag):
        try:
            op = scope.get_by_text(valor, exact=True)
            if op.count() > 0:
                op.last.click(timeout=8000)
                time.sleep(6)
                log(f"{nombre}: {txt} -> {valor}")
                return True
        except Exception:
            pass
    log(f"{nombre}: NO se pudo elegir {valor}")
    try:
        pag.keyboard.press("Escape")
    except Exception:
        pass
    return False


def abrir_menu_descargar(pag):
    """Busca el boton Download de la barra en la pagina y en los frames; si no, clic por coordenadas."""
    cand = []
    for si, scope in enumerate(todos_los_scopes(pag)):
        try:
            loc = scope.locator("button, [role=button], [data-tb-test-id], [title], [aria-label]")
            for k in range(min(loc.count(), 400)):
                el = loc.nth(k)
                try:
                    b = el.bounding_box()
                    if not b or b["y"] > 90 or b["x"] < 1300:
                        continue
                    at = el.evaluate("e => [e.getAttribute('aria-label')||'', e.getAttribute('title')||'', e.getAttribute('data-tb-test-id')||'', (e.innerText||'').trim().slice(0,20)]")
                    cand.append((si, k, round(b["x"]), round(b["y"]), at))
                except Exception:
                    pass
        except Exception:
            pass
    for c in cand:
        log("  barra:", c)
    for si, k, x, y, at in cand:
        if any("download" in (a or "").lower() or "descarg" in (a or "").lower() for a in at):
            try:
                todos_los_scopes(pag)[si].locator("button, [role=button], [data-tb-test-id], [title], [aria-label]").nth(k).click(timeout=8000)
                time.sleep(2)
                log("  Download abierto por atributo")
                return True
            except Exception as e:
                log("  clic por atributo fallo:", type(e).__name__)
    # respaldo: el icono Download esta entre los iconos de comentarios y pantalla completa
    for x, y in ((1708, 57), (1722, 57), (1727, 57)):
        try:
            pag.mouse.click(x, y); time.sleep(2)
            vis = textos_visibles(pag)
            if any(re.search(r"crosstab|image|pdf", t, re.I) for t in vis):
                log(f"  Download abierto por coordenadas ({x},{y})")
                return True
        except Exception:
            pass
    return False


def textos_visibles(pag, selector="button, [role=menuitem], [role=radio], label, li, a", maxn=80):
    out = []
    for scope in todos_los_scopes(pag):
        try:
            loc = scope.locator(selector)
            for k in range(min(loc.count(), maxn)):
                try:
                    t = loc.nth(k).inner_text(timeout=800).strip()
                    if t and len(t) < 45 and "\n" not in t:
                        out.append(t)
                except Exception:
                    pass
        except Exception:
            pass
    return sorted(set(out))


def bajar_hoja(pag, fr, hoja, destino):
    # 1) seleccionar la hoja (clic en su título)
    try:
        fr.get_by_text(hoja, exact=True).first.click(timeout=10000)
    except Exception as e:
        log(f"  no se pudo clickear el titulo {hoja!r}: {type(e).__name__}")
        return False
    time.sleep(2)
    # 2) menú Download
    if not abrir_menu_descargar(pag):
        log("  no se pudo abrir el menu Download"); shot(pag, f"err_menu_{destino}"); return False
    shot(pag, f"menu_{destino}")
    log("  menu:", [t for t in textos_visibles(pag) if re.search(r"image|data|crosstab|pdf|power|imagen|datos|tabla", t, re.I)])
    # 3) Crosstab
    clicked = False
    for scope in todos_los_scopes(pag):
        try:
            it = scope.get_by_text(re.compile(r"^(Crosstab|Tabla de referencias cruzadas|Datos de tabla)$", re.I))
            if it.count() > 0:
                it.first.click(timeout=8000); clicked = True; break
        except Exception:
            pass
    if not clicked:
        log("  no se encontro la opcion Crosstab"); return False
    time.sleep(2)
    shot(pag, f"dialogo_{destino}")
    log("  dialogo:", textos_visibles(pag)[:40])
    # si pide elegir hoja dentro del dialogo
    for scope in todos_los_scopes(pag):
        try:
            h = scope.get_by_text(hoja, exact=True)
            if h.count() > 0 and h.last.is_visible():
                h.last.click(timeout=5000); log("  hoja elegida en el dialogo"); break
        except Exception:
            pass
    # formato CSV
    for scope in todos_los_scopes(pag):
        try:
            csv_ = scope.get_by_text(re.compile(r"^CSV$"))
            if csv_.count() > 0:
                csv_.first.click(timeout=5000); log("  formato CSV elegido"); break
        except Exception:
            pass
    time.sleep(1)
    shot(pag, f"dialogo_csv_{destino}")
    # boton Download
    for scope in todos_los_scopes(pag):
        try:
            b = scope.get_by_role("button", name=re.compile(r"^(Download|Descargar)$", re.I))
            if b.count() > 0:
                with pag.expect_download(timeout=90000) as d:
                    b.last.click(timeout=8000)
                ruta = os.path.join(SALIDA_DIR, destino + ".csv")
                d.value.save_as(ruta)
                n = open(ruta, "rb").read().count(b"\n")
                log(f"  DESCARGADO {destino}.csv ({n} filas)")
                return True
        except Exception as e:
            log(f"  boton Download fallo: {type(e).__name__} {str(e)[:100]}")
    return False


with sync_playwright() as p:
    nav = p.chromium.launch(headless=True)
    ctx = nav.new_context(viewport={"width": 1900, "height": 1000}, accept_downloads=True)
    pag = ctx.new_page()
    login(pag)
    pag.goto(URL_VISTA, wait_until="domcontentloaded", timeout=90000)
    fr = frame_viz(pag)
    if fr is None:
        raise SystemExit("no cargo el tablero")
    # origen: SELL IN (como lo ve la persona usuaria)
    try:
        elegir_en_control(pag, fr, re.compile(r"^SELL (IN|OUT)$"), ORIGEN, "ORIGEN")
    except Exception as e:
        log("ORIGEN no se pudo ajustar:", type(e).__name__)
    for mes in MESES:
        fr = frame_viz(pag, intentos=3) or fr
        if not elegir_en_control(pag, fr, RE_FECHA, mes, "FECHA"):
            continue
        shot(pag, f"mes_{mes.replace('/', '-')}")
        for hoja in HOJAS:
            destino = f"{mes.replace('/', '-')}_{hoja.replace(' ', '_')}"
            log(f"== {mes} / {hoja}")
            try:
                bajar_hoja(pag, fr, hoja, destino)
            except Exception as e:
                log("  error:", type(e).__name__, str(e)[:120])
            try:
                pag.keyboard.press("Escape")
            except Exception:
                pass
            time.sleep(1)
    nav.close()
