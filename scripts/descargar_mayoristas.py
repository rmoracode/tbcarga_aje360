"""Descarga exclusiva del canal Mayoristas, con mes/a?o comprobados en el archivo."""
import csv
import io
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

CANAL = "TERCERO MAYORISTAS"
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")


def validar_csv(raw, mes, anio):
    if raw.startswith(b"PK"):
        import openpyxl
        libro = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
        valores = iter(libro.active.values)
        encabezados = next(valores)
        filas = [dict(zip(encabezados, fila)) for fila in valores]
        libro.close()
    else:
        texto = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8-sig")
        filas = list(csv.DictReader(io.StringIO(texto), delimiter="\t"))
    if not filas:
        raise ValueError("Descarga vacia: se conserva el parquet vigente")
    campo_mes = next((c for c in filas[0] if "fecha_liquidacion" in c), None)
    if not campo_mes or any(f[campo_mes] != f"{mes} de {anio}" for f in filas):
        raise ValueError("La descarga no corresponde exclusivamente al mes solicitado")
    if any(f.get("desc_canal") != CANAL for f in filas):
        raise ValueError("La descarga mezcla canales o no es Mayoristas")
    if not all(f.get("cod_cliente") and f.get("nomb_sucursal") for f in filas):
        raise ValueError("Faltan claves de cliente/sucursal")
    return {"filas": len(filas), "clientes": len({f["cod_cliente"] for f in filas}),
            "sucursales": len({f["nomb_sucursal"] for f in filas}), "mes": mes, "anio": anio}


def main():
    ahora = datetime.now(timezone.utc) - timedelta(hours=6)
    mes = os.environ.get("MES_OBJETIVO") or MESES[ahora.month - 1]
    anio = os.environ.get("ANIO_OBJETIVO") or str(ahora.year)
    if mes not in MESES or not anio.isdigit():
        raise ValueError("Mes/anio invalido")
    os.environ["MES_OBJETIVO"] = mes
    os.environ["ANIO_OBJETIVO"] = anio
    os.environ["MES_A_DESMARCAR"] = ""
    os.environ["SUCURSAL"] = "MAYORISTAS_TODAS"
    os.environ["FORMATO_SALIDA"] = "Excel"
    import descargar
    descargar.URL_VISTA = ("https://bitableau.ajegroup.com/#/site/Cam/views/Reportera_Comercial/DATAPARAANALISIS?" +
                           urlencode({":iid": "1", "desc_canal": CANAL, ":refresh": "yes"}))
    descargar.main()
    archivos = list(Path(descargar.SALIDA_DIR).glob("*.xlsx"))
    if len(archivos) != 1:
        raise ValueError("Se esperaba exactamente un Excel completo de Mayoristas")
    print(validar_csv(archivos[0].read_bytes(), mes, anio), flush=True)


if __name__ == "__main__":
    main()
