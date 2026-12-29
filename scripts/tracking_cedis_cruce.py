"""scripts/tracking_cedis_cruce.py -- cruza SUCURSAL (CEDI) x CANAL en el tablero «Vertical» de Tracking Cedis y baja,
por cada combinación, la tabla «Vertical xMarca» (Download > Crosstab > CSV). Una corrida = un mes.
Variables: MES ("1/12/2026"), CEDIS ("GT AMATI,GT Z17" o vacío = todos), CANALES (vacío = todos), HOJAS (default Vertical xMarca),
ORIGEN (SELL IN), DEBUG_CAPTURAS. Log sin valores de negocio (repo público)."""
import os
import re
import time

from playwright.sync_api import sync_playwright

SALIDA_DIR = os.environ.get("SALIDA_DIR", "./salida")
os.makedirs(SALIDA_DIR, exist_ok=True)
URL_LOGIN = "https://bitableau.ajegroup.com/#/signin"
URL_VISTA = "https://bitableau.ajegroup.com/#/site/Cam/views/TrackingCEDIS/Vertical?:iid=1"
MES = os.environ.get("MES", "1/12/2026").strip()
CEDIS = [c.strip() for c in os.environ.get("CEDIS", "").split(",") if c.strip()] or ["GT AMATI", "GT Z17", "GT VN", "GT MIXCO", "GT TECULUTAN", "GT CHIMAL", "GT XELA", "GT BARBERENA", "GT MAZATE", "GT SAN MARCOS", "GT PLANTA"]
CANALES = [c.strip() for c in os.environ.get("CANALES", "").split(",") if c.strip()] or ["ECONORED", "TRADICIONAL", "TERCERO MAYORISTAS", "MODERNO", "HORECA", "HOGAR OFICINA DELIVERY", "INSTITUCIONAL", "E-COMMERCE", "CRUCERISTAS", "OTROS CONSUMO EN EL LUGAR"]
HOJAS = [h.strip() for h in os.environ.get("HOJAS", "Vertical xMarca").split(",") if h.strip()]
ORIGEN = os.environ.get("ORIGEN", "SELL IN")
DEBUG = os.environ.get("DEBUG_CAPTURAS", "0") == "1"
RE_FECHA = re.compile(r"^\d{1,2}/\d{1,2}/\d{4}$")


def log(*a):
    print(*a, flush=True)


def shot(pag, nombre):
    if DEBUG:
        try:
            pag.screenshot(path=os.path.join(SALIDA_DIR, nombre + ".png"))
        except Exception:
            pass


def login(pag):
    u = os.environ["TABLEAU_USER"].strip(); c = os.environ["TABLEAU_PASSWORD"]
    pag.goto(URL_LOGIN, wait_until="domcontentloaded", timeout=60000); pag.wait_for_timeout(5000)
    cu = next((pag.locator(s).first for s in ["input[name='username']", "input#username", "input[type='text']"] if pag.locator(s).count() > 0), None)
    cc = next((pag.locator(s).first for s in ["input[name='password']", "input#password", "input[type='password']"] if pag.locator(s).count() > 0), None)
    cu.fill(u); cc.fill(c); cc.press("Enter"); pag.wait_for_timeout(10000)
    if pag.locator("input[type='password']").count() > 0:
        raise SystemExit("login rechazado")
    log("sesion iniciada")


def scopes(pag):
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


def elegir_actual(pag, fr, actual_re, valor, nombre):
    actual = fr.get_by_text(actual_re).first
    txt = actual.inner_text().strip()
    if txt == valor:
        return True
    try:
        actual.click(timeout=15000)
    except Exception:
        actual.click(force=True)
    time.sleep(2)
    for sc in scopes(pag):
        try:
            op = sc.get_by_text(valor, exact=True)
            if op.count() > 0:
                op.last.click(timeout=8000); time.sleep(6)
                log(f"{nombre} -> {valor}")
                return True
        except Exception:
            pass
    return False


def popup_info(pag, etiqueta):
    """Lista (sin valores de negocio) las opciones del popup abierto: texto y si esta marcada."""
    out = []
    for sc in scopes(pag):
        try:
            ins = sc.locator("input[type=checkbox]:visible, input[type=radio]:visible")
            for k in range(min(ins.count(), 40)):
                el = ins.nth(k)
                try:
                    t = el.evaluate("e=>{let l=e.closest('label');if(l)return l.innerText.trim();let p=e.parentElement;for(let k=0;k<4&&p;k++){if(p.innerText&&p.innerText.trim())return p.innerText.trim().slice(0,40);p=p.parentElement}return ''}")
                    out.append((t, el.is_checked(), el.get_attribute("type")))
                except Exception:
                    pass
        except Exception:
            pass
    log(f"  popup {etiqueta}:", out[:20])
    return out


def poner_filtro(pag, fr, etiqueta, valor):
    """Filtro de seleccion unica/multiple por etiqueta ('CEDI:' / 'CANAL:'): deja SOLO `valor` marcado."""
    try:
        lab = fr.get_by_text(etiqueta, exact=True).first
        b = lab.bounding_box()
        pag.mouse.click(b["x"] + 30, b["y"] + b["height"] + 14)
    except Exception as e:
        log(f"  {etiqueta} no se pudo abrir: {type(e).__name__}")
        return False
    time.sleep(2)
    info = popup_info(pag, etiqueta)
    sc_ok = None
    for sc in scopes(pag):
        try:
            if sc.locator("input[type=checkbox]:visible, input[type=radio]:visible").count() > 0:
                sc_ok = sc; break
        except Exception:
            pass
    if sc_ok is None:
        # lista sin inputs (desplegable nativo): clic en el texto
        for sc in scopes(pag):
            try:
                op = sc.get_by_text(valor, exact=True)
                if op.count() > 0:
                    op.last.click(timeout=8000); time.sleep(5); log(f"  {etiqueta} {valor} (texto)"); return True
            except Exception:
                pass
        return False
    ins = sc_ok.locator("input[type=checkbox]:visible, input[type=radio]:visible")
    tipo = ins.first.get_attribute("type")
    def txt(el):
        return el.evaluate("e=>{let l=e.closest('label');if(l)return l.innerText.trim();let p=e.parentElement;for(let k=0;k<4&&p;k++){if(p.innerText&&p.innerText.trim())return p.innerText.trim().slice(0,40);p=p.parentElement}return ''}")
    if tipo == "checkbox":
        # desmarcar todo lo que este marcado, luego marcar solo el valor
        for k in range(ins.count()):
            try:
                if ins.nth(k).is_checked() and txt(ins.nth(k)).strip().lower() not in (valor.lower(),):
                    ins.nth(k).click(timeout=5000)
            except Exception:
                pass
        for k in range(ins.count()):
            try:
                if txt(ins.nth(k)).strip().lower() == valor.lower() and not ins.nth(k).is_checked():
                    ins.nth(k).click(timeout=5000)
            except Exception:
                pass
        time.sleep(1)
        for sc in (sc_ok, pag, fr):
            try:
                ap = sc.get_by_text(re.compile(r"^(Apply|Aplicar)$"))
                if ap.count() > 0:
                    ap.first.click(timeout=8000); break
            except Exception:
                pass
    else:
        for k in range(ins.count()):
            try:
                if txt(ins.nth(k)).strip().lower() == valor.lower():
                    ins.nth(k).click(timeout=5000); break
            except Exception:
                pass
    time.sleep(6)
    try:
        pag.keyboard.press("Escape")
    except Exception:
        pass
    log(f"  {etiqueta} -> {valor}")
    return True


def abrir_menu_descargar(pag):
    cand = []
    for si, sc in enumerate(scopes(pag)):
        try:
            loc = sc.locator("button, [role=button], [data-tb-test-id], [title], [aria-label]")
            for k in range(min(loc.count(), 400)):
                el = loc.nth(k)
                try:
                    b = el.bounding_box()
                    if not b or b["y"] > 90 or b["x"] < 1300:
                        continue
                    at = el.evaluate("e=>[e.getAttribute('aria-label')||'',e.getAttribute('title')||'',e.getAttribute('data-tb-test-id')||'']")
                    cand.append((si, k, at))
                except Exception:
                    pass
        except Exception:
            pass
    for si, k, at in cand:
        if any("download" in (a or "").lower() for a in at):
            try:
                scopes(pag)[si].locator("button, [role=button], [data-tb-test-id], [title], [aria-label]").nth(k).click(timeout=8000)
                time.sleep(2)
                return True
            except Exception:
                pass
    return False


def bajar_hoja(pag, fr, hoja, destino):
    try:
        fr.get_by_text(hoja, exact=True).first.click(timeout=10000)
    except Exception as e:
        log(f"  titulo {hoja!r} no clickeable: {type(e).__name__}"); return False
    time.sleep(1)
    if not abrir_menu_descargar(pag):
        log("  sin menu Download"); return False
    for sc in scopes(pag):
        try:
            it = sc.get_by_text(re.compile(r"^(Crosstab|Tabla de referencias cruzadas)$", re.I))
            if it.count() > 0:
                it.first.click(timeout=8000); break
        except Exception:
            pass
    time.sleep(2)
    for sc in scopes(pag):
        try:
            c = sc.get_by_text(re.compile(r"^CSV$"))
            if c.count() > 0:
                c.first.click(timeout=5000); break
        except Exception:
            pass
    time.sleep(1)
    for sc in scopes(pag):
        try:
            b = sc.get_by_role("button", name=re.compile(r"^(Download|Descargar)$", re.I))
            if b.count() > 0:
                with pag.expect_download(timeout=90000) as d:
                    b.last.click(timeout=8000)
                ruta = os.path.join(SALIDA_DIR, destino + ".csv")
                d.value.save_as(ruta)
                n = open(ruta, "rb").read().count(b"\n")
                log(f"  OK {destino} ({n} filas)")
                return True
        except Exception as e:
            log(f"  Download fallo: {type(e).__name__}")
    return False


def limpiar(s):
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")


with sync_playwright() as p:
    nav = p.chromium.launch(headless=True)
    ctx = nav.new_context(viewport={"width": 1900, "height": 1000}, accept_downloads=True)
    pag = ctx.new_page()
    login(pag)
    pag.goto(URL_VISTA, wait_until="domcontentloaded", timeout=90000)
    fr = frame_viz(pag)
    if fr is None:
        raise SystemExit("no cargo el tablero")
    elegir_actual(pag, fr, re.compile(r"^SELL (IN|OUT)$"), ORIGEN, "ORIGEN")
    fr = frame_viz(pag, 2) or fr
    if not elegir_actual(pag, fr, RE_FECHA, MES, "FECHA"):
        raise SystemExit("no se pudo elegir el mes")
    shot(pag, "00_mes")
    hechos = 0
    for cedi in CEDIS:
        fr = frame_viz(pag, 2) or fr
        if not poner_filtro(pag, fr, "CEDI:", cedi):
            log(f"CEDI {cedi}: no se pudo filtrar"); continue
        shot(pag, f"cedi_{limpiar(cedi)}")
        for canal in CANALES:
            fr = frame_viz(pag, 2) or fr
            if not poner_filtro(pag, fr, "CANAL:", canal):
                log(f"  canal {canal}: no se pudo filtrar"); continue
            shot(pag, f"canal_{limpiar(cedi)}_{limpiar(canal)}")
            for hoja in HOJAS:
                dest = f"{limpiar(MES)}__{limpiar(cedi)}__{limpiar(canal)}__{limpiar(hoja)}"
                try:
                    if bajar_hoja(pag, fr, hoja, dest):
                        hechos += 1
                except Exception as e:
                    log("  error:", type(e).__name__, str(e)[:100])
                try:
                    pag.keyboard.press("Escape")
                except Exception:
                    pass
    log("archivos:", hechos)
    nav.close()
