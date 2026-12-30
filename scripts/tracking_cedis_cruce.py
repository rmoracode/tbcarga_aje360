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
CANALES_SOLO = [c.strip() for c in os.environ.get("CANALES", "").split(",") if c.strip()]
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
        for f in pag.frames:
            try:
                if f.get_by_text(RE_FECHA).count() > 0:
                    return f
            except Exception:
                pass
        time.sleep(5)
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


def leer_tsv(ruta):
    raw = open(ruta, "rb").read()
    for enc in ("utf-16", "utf-8-sig", "latin-1"):
        try:
            t = raw.decode(enc); break
        except Exception:
            continue
    return [l.split("\t") for l in t.splitlines() if l.strip()]


def canales_con_datos(ruta):
    """Canales (filas de xCanal, sin Grand Total) con alguna medida distinta de cero."""
    out = []
    for r in leer_tsv(ruta)[1:]:
        if not r or not r[0].strip() or r[0].strip().lower() in ("grand total", "total general"):
            continue
        for v in r[1:]:
            v = v.strip().replace(",", "").replace("%", "")
            try:
                if abs(float(v)) > 0:
                    out.append(r[0].strip()); break
            except Exception:
                pass
    return out


def canal_todo(pag, fr):
    """Deja el filtro CANAL en (All)."""
    for intento in range(3):
        try:
            pag.keyboard.press("Escape"); time.sleep(1)
            lab = fr.get_by_text("CANAL:", exact=True).first
            b = lab.bounding_box()
            pag.mouse.click(b["x"] + 30, b["y"] + b["height"] + 14); time.sleep(2)
            for sc in scopes(pag):
                try:
                    ins = sc.locator("input[type=checkbox]:visible")
                    if ins.count() == 0:
                        continue
                    for k in range(ins.count()):
                        t = ins.nth(k).evaluate("e=>{let l=e.closest('label');if(l)return l.innerText.trim();let p=e.parentElement;for(let k=0;k<4&&p;k++){if(p.innerText&&p.innerText.trim())return p.innerText.trim().slice(0,40);p=p.parentElement}return ''}")
                        if t.strip() == "(All)":
                            if not ins.nth(k).is_checked():
                                ins.nth(k).click(timeout=5000)
                            for sc2 in (sc, pag, fr):
                                try:
                                    ap = sc2.get_by_text(re.compile(r"^(Apply|Aplicar)$"))
                                    if ap.count() > 0:
                                        ap.first.click(timeout=5000); break
                                except Exception:
                                    pass
                            time.sleep(6)
                            try:
                                pag.keyboard.press("Escape")
                            except Exception:
                                pass
                            log("  CANAL -> (All)")
                            return True
                except Exception:
                    pass
        except Exception:
            pass
        time.sleep(2)
    return False


def filtrar_con_reintento(pag, fr, etiqueta, valor, intentos=3):
    for _ in range(intentos):
        try:
            pag.keyboard.press("Escape")
        except Exception:
            pass
        time.sleep(1)
        if poner_filtro(pag, fr, etiqueta, valor):
            return True
    return False


def preparar(pag, cedi=None, canal=None):
    """Recarga el tablero y deja origen, mes y (opcional) sucursal/canal.
    Orden importante: CANAL=(All) ANTES de elegir la sucursal (si no, el clic en (All) toca la lista de sucursales)."""
    for intento in range(3):
        try:
            pag.goto(URL_VISTA, wait_until="domcontentloaded", timeout=90000)
        except Exception as e:
            log("  recarga fallo:", type(e).__name__)
        fr = frame_viz(pag, 30)
        if fr is None:
            continue
        elegir_actual(pag, fr, re.compile(r"^SELL (IN|OUT)$"), ORIGEN, "ORIGEN")
        fr = frame_viz(pag, 6) or fr
        if not elegir_actual(pag, fr, RE_FECHA, MES, "FECHA"):
            continue
        fr = frame_viz(pag, 6) or fr
        if not canal:
            if not canal_todo(pag, fr):
                log("  aviso: no se pudo confirmar CANAL=(All)")
            try:
                pag.keyboard.press("Escape")
            except Exception:
                pass
            time.sleep(1)
            fr = frame_viz(pag, 6) or fr
        if cedi and not filtrar_con_reintento(pag, fr, "CEDI:", cedi):
            continue
        fr = frame_viz(pag, 6) or fr
        if canal and not filtrar_con_reintento(pag, fr, "CANAL:", canal):
            continue
        return frame_viz(pag, 6) or fr
    return None


def bajar_seguro(pag, fr, hoja, dest, cedi, canal):
    """Intenta bajar la hoja; si la pantalla quedo en mal estado, recarga y reintenta una vez."""
    if bajar_hoja(pag, fr, hoja, dest):
        return True, fr
    try:
        pag.keyboard.press("Escape")
    except Exception:
        pass
    fr2 = preparar(pag, cedi, canal)
    if fr2 is None:
        return False, fr
    return bajar_hoja(pag, fr2, hoja, dest), fr2


with sync_playwright() as p:
    nav = p.chromium.launch(headless=True)
    ctx = nav.new_context(viewport={"width": 1900, "height": 1000}, accept_downloads=True)
    pag = ctx.new_page()
    login(pag)
    hechos = 0
    mes_k = limpiar(MES)
    for cedi in CEDIS:
        fr = preparar(pag, cedi)
        if fr is None:
            log(f"CEDI {cedi}: no se pudo preparar"); continue
        base = f"{mes_k}__{limpiar(cedi)}__TODOS__"
        ok_canal = False
        for hoja in ("Vertical xCanal", "Vertical xMarca", "Vertical xFamilia"):
            try:
                ok, fr = bajar_seguro(pag, fr, hoja, base + limpiar(hoja), cedi, None)
                if ok:
                    hechos += 1
                    if hoja == "Vertical xCanal":
                        ok_canal = True
            except Exception as e:
                log("  error:", type(e).__name__, str(e)[:100])
            try:
                pag.keyboard.press("Escape")
            except Exception:
                pass
        lista = CANALES
        if ok_canal:
            try:
                lista = canales_con_datos(os.path.join(SALIDA_DIR, base + "Vertical_xCanal.csv")) or CANALES
            except Exception as e:
                log("  no se pudo leer xCanal:", e)
        log(f"CEDI {cedi}: canales con datos = {len(lista)}")
        for canal in lista:
            if not canal.strip() or (CANALES_SOLO and canal not in CANALES_SOLO):
                continue
            fr = frame_viz(pag, 6) or fr
            if not filtrar_con_reintento(pag, fr, "CANAL:", canal):
                fr = preparar(pag, cedi, canal)
                if fr is None:
                    log(f"  canal {canal}: no se pudo filtrar"); continue
            dest = f"{mes_k}__{limpiar(cedi)}__{limpiar(canal)}__Vertical_xMarca"
            try:
                ok, fr = bajar_seguro(pag, fr, "Vertical xMarca", dest, cedi, canal)
                if ok:
                    hechos += 1
                else:
                    log(f"  sin tabla de marcas: {cedi} / {canal}")
            except Exception as e:
                log("  error:", type(e).__name__, str(e)[:100])
            try:
                pag.keyboard.press("Escape")
            except Exception:
                pass
    log("archivos:", hechos)
    nav.close()
