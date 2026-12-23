"""
Solemne II - Programación II
Análisis de indicadores económicos de Chile usando la API pública mindicador.cl

Integrantes:
    - Luisa Ulloa
    - Nombre Apellido 2
    - Nombre Apellido 3
    - Nombre Apellido 4

API utilizada: https://mindicador.cl  (listado de APIs públicas en Chile, sección Economía)
Ejecutar:      streamlit run app.py
"""

import json
from concurrent.futures import ThreadPoolExecutor

import matplotlib.pyplot as plt
import pandas as pd
import requests
import streamlit as st

URL_API = "https://mindicador.cl/api"
INDICADORES = {
    "dolar": "Dólar observado", "euro": "Euro", "uf": "Unidad de Fomento (UF)",
    "utm": "Unidad Tributaria Mensual (UTM)", "libra_cobre": "Libra de cobre (USD)", "bitcoin": "Bitcoin (USD)",
    "ipc": "IPC (variación % mensual)", "imacec": "Imacec (%)", "tasa_desempleo": "Tasa de desempleo (%)",
    "tpm": "Tasa de Política Monetaria (%)",
}
DIARIOS = ["dolar", "euro", "uf", "libra_cobre", "bitcoin"]
PORCENTAJES = ["ipc", "imacec", "tasa_desempleo", "tpm"]  # estos ya vienen en %, sacarles % de nuevo daba cualquier cosa
MESES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
AZUL, NARANJO, CELESTE, VERDE, ROJO = "#1F4E79", "#E8702A", "#5B9BD5", "#2E8B57", "#C0392B"

plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.alpha": 0.3, "axes.titleweight": "bold", "axes.titlelocation": "left",
                     "axes.prop_cycle": plt.cycler(color=[AZUL, NARANJO, CELESTE, VERDE, "#8E44AD", "#7F8C8D"])})


def num(x, dec=2):
    # python usa 1,000.50 y en chile se escribe 1.000,50, por eso cambiamos los signos
    return f"{x:,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")


# ---------------------------------------------------------------
# 1. CONSULTA A LA API (GET)
# ---------------------------------------------------------------
def consultar_api(indicador, anio):
    """Hace el GET a mindicador.cl/api/{indicador}/{año} y trae todos los valores de ese año."""
    respuesta = requests.get(f"{URL_API}/{indicador}/{anio}", timeout=30)
    respuesta.raise_for_status()
    datos = json.loads(respuesta.text)
    return datos["serie"], datos["unidad_medida"]


@st.cache_data(ttl=3600)
def ultimos_valores(indicador):
    datos = json.loads(requests.get(f"{URL_API}/{indicador}", timeout=30).text)
    return [d["valor"] for d in datos["serie"][:2]], datos["serie"][0]["fecha"][:10]


@st.cache_data(ttl=3600)
def valores_de_hoy():
    return json.loads(requests.get(URL_API, timeout=30).text)


def intentar(par):
    try:
        return consultar_api(*par)
    except (requests.RequestException, KeyError, ValueError):
        return None


@st.cache_data(ttl=3600)
def obtener_datos(indicadores, anios):
    """Antes era un for normal y se demoraba mucho, con ThreadPoolExecutor se hacen 8 consultas a la vez."""
    pares = [(ind, anio) for ind in indicadores for anio in anios]
    with ThreadPoolExecutor(max_workers=8) as ex:
        respuestas = list(ex.map(intentar, pares))
    filas, errores = [], []
    for (ind, anio), r in zip(pares, respuestas):
        if r is None:
            errores.append(f"{INDICADORES[ind]} {anio}")
            continue
        filas += [{"indicador": ind, "fecha": d["fecha"], "valor": d["valor"], "unidad": r[1]} for d in r[0]]
    return pd.DataFrame(filas), errores


# ---------------------------------------------------------------
# 2. PROCESAMIENTO CON PANDAS
# ---------------------------------------------------------------
def limpiar(df):
    # las fechas vienen como texto con hora y zona horaria, las dejamos solo como fecha
    df["fecha"] = pd.to_datetime(df["fecha"]).dt.tz_localize(None).dt.normalize()
    df["valor"] = pd.to_numeric(df["valor"], errors="coerce")
    df = df.dropna(subset=["valor"]).drop_duplicates(["indicador", "fecha"])
    df["nombre"] = df["indicador"].map(INDICADORES)
    df["anio"], df["mes"] = df["fecha"].dt.year, df["fecha"].dt.month
    return df.sort_values(["indicador", "fecha"])


def resumen(df):
    # recorremos cada indicador y guardamos sus datos principales en una tabla
    filas = []
    for ind, g in df.groupby("indicador"):
        ini, fin = g["valor"].iloc[0], g["valor"].iloc[-1]
        filas.append({"Indicador": INDICADORES[ind], "Primer valor": ini, "Último valor": fin,
                      "Variación %": None if ind in PORCENTAJES else (fin / ini - 1) * 100,
                      "Cambio (puntos)": fin - ini if ind in PORCENTAJES else None,
                      "Mínimo": g["valor"].min(), "Fecha mínimo": g.loc[g["valor"].idxmin(), "fecha"].date(),
                      "Máximo": g["valor"].max(), "Fecha máximo": g.loc[g["valor"].idxmax(), "fecha"].date(),
                      "Promedio": g["valor"].mean(), "Datos": len(g)})
    return pd.DataFrame(filas).set_index("Indicador")


# ---------------------------------------------------------------
# 3. INTERFAZ CON STREAMLIT
# ---------------------------------------------------------------
st.set_page_config(page_title="Indicadores económicos de Chile", layout="wide")
st.markdown(f"""<style>
.block-container {{padding-top: 1.5rem;}}
.banner {{background: linear-gradient(90deg, {AZUL}, #2E6DA4); color: white; padding: 22px 28px;
          border-radius: 12px; margin-bottom: 18px;}}
.banner h1 {{color: white; margin: 0; font-size: 2rem;}} .banner p {{color: #DCE6F2; margin: 4px 0 0 0;}}
div[data-testid="stMetric"] {{background: rgba(128, 128, 128, 0.10); border-left: 5px solid {NARANJO};
                              padding: 10px 14px; border-radius: 8px;}}
.dato {{background: rgba(232, 112, 42, 0.12); border-left: 4px solid {NARANJO}; padding: 10px 14px; border-radius: 6px;
        margin: 6px 0 14px 0;}}
</style>
<div class="banner"><h1>Indicadores económicos de Chile</h1>
<p>Datos en vivo desde la API pública mindicador.cl · Solemne II · Programación II</p></div>""",
            unsafe_allow_html=True)


def dato(texto):
    st.markdown(f'<div class="dato">{texto}</div>', unsafe_allow_html=True)


try:
    hoy = valores_de_hoy()
    for col, ind in zip(st.columns(5), ["dolar", "euro", "uf", "utm", "libra_cobre"]):
        (actual, anterior), fecha = ultimos_valores(ind)
        col.metric(INDICADORES[ind].split(" (")[0], num(actual), f"{(actual / anterior - 1) * 100:+.2f}%",
                   help=f"Dato del {fecha}. La flecha compara con el valor anterior.")
except (requests.RequestException, KeyError, ValueError, IndexError):
    st.error("No se pudo conectar con mindicador.cl. Revisa tu conexión a internet.")
    st.stop()

st.sidebar.header("Filtros")
elegidos = st.sidebar.multiselect("Indicadores", list(INDICADORES), default=["dolar", "euro", "libra_cobre"],
                                  format_func=lambda x: INDICADORES[x])
desde, hasta = st.sidebar.slider("Años", 2015, 2026, (2023, 2026))
st.sidebar.caption("Cada indicador y año es una consulta a la API. La primera carga puede tardar unos segundos.")

if not elegidos:
    st.info("Elige al menos un indicador en la barra lateral.")
    st.stop()
with st.spinner("Consultando la API..."):
    df, errores = obtener_datos(tuple(elegidos), tuple(range(desde, hasta + 1)))
if errores:
    st.warning("No se pudieron obtener: " + ", ".join(errores))
if df.empty:
    st.warning("La API no devolvió datos para esos filtros.")
    st.stop()
df = limpiar(df)

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(["Evolución", "Comparación", "Por mes", "Estadísticas",
                                              "Conversor", "Datos"])

with tab1:  # grafico de linea de un indicador + cuanto cambia por dia
    c1, c2 = st.columns([3, 1])
    ind = c1.selectbox("Indicador", elegidos, format_func=lambda x: INDICADORES[x])
    ventana = c2.select_slider("Promedio móvil (datos)", [0, 7, 30, 90], value=30)
    datos = df[df["indicador"] == ind].set_index("fecha")["valor"]
    fig, ax = plt.subplots(figsize=(11, 4))
    ax.plot(datos.index, datos.values, linewidth=1.4, label=INDICADORES[ind])
    if ventana and len(datos) > ventana:
        ax.plot(datos.index, datos.rolling(ventana).mean(), color=NARANJO, linewidth=2.2,
                label=f"Promedio móvil {ventana}")
    ax.scatter([datos.idxmax()], [datos.max()], color=VERDE, zorder=5, s=50, label="Máximo")
    ax.scatter([datos.idxmin()], [datos.min()], color=ROJO, zorder=5, s=50, label="Mínimo")
    ax.set_title(f"{INDICADORES[ind]} ({desde}-{hasta})")
    ax.set_ylabel(df.loc[df["indicador"] == ind, "unidad"].iloc[0])
    ax.legend()
    st.pyplot(fig)
    if ind in PORCENTAJES:
        cambio = f"un cambio de <b>{datos.iloc[-1] - datos.iloc[0]:+.2f} puntos</b>"
    else:
        cambio = f"una variación de <b>{(datos.iloc[-1] / datos.iloc[0] - 1) * 100:+.1f}%</b>"
    dato(f"Entre el {datos.index[0]:%d-%m-%Y} y el {datos.index[-1]:%d-%m-%Y} pasó de <b>{num(datos.iloc[0])}</b> "
         f"a <b>{num(datos.iloc[-1])}</b>, {cambio}. El máximo fue {num(datos.max())} el {datos.idxmax():%d-%m-%Y} "
         f"y el mínimo {num(datos.min())} el {datos.idxmin():%d-%m-%Y}.")
    if ind in DIARIOS:
        cambios = datos.pct_change().dropna() * 100
        fig, ax = plt.subplots(figsize=(11, 3))
        ax.hist(cambios, bins=40, color=CELESTE, edgecolor="white")
        ax.set_title("¿Cuánto cambia de un día para otro?")
        ax.set_xlabel("Variación respecto al día anterior (%)")
        ax.set_ylabel("N° de días")
        st.pyplot(fig)
        dato(f"En promedio cambia <b>{cambios.abs().mean():.2f}%</b> por día. La mayor subida fue de "
             f"{cambios.max():+.2f}% y la mayor caída de {cambios.min():+.2f}%. Subió en "
             f"{(cambios > 0).mean():.0%} de los días.")

with tab2:  # base 100: no se podian comparar porque la UF vale 40 mil y el cobre 5
    st.subheader("¿Cuál subió más? Comparación con base 100")
    st.write("Cada indicador tiene una escala distinta (la UF vale más de 40 mil pesos y el cobre unos pocos "
             "dólares), así que se llevan a **base 100**: el primer valor de cada uno vale 100.")
    ancha = df.pivot_table(index="fecha", columns="indicador", values="valor").sort_index().ffill()
    ancha = ancha[[c for c in ancha.columns if c not in PORCENTAJES]]
    if ancha.empty:
        st.info("Elige al menos un indicador en pesos o dólares (los que están en % no se comparan en base 100).")
    else:
        base100 = ancha / ancha.bfill().iloc[0] * 100
        fig, ax = plt.subplots(figsize=(11, 4.5))
        for col in base100.columns:
            ax.plot(base100.index, base100[col], linewidth=1.6, label=INDICADORES[col])
        ax.axhline(100, color="gray", linestyle="--", linewidth=1)
        ax.set_ylabel("Base 100")
        ax.legend()
        st.pyplot(fig)
        final = base100.iloc[-1].sort_values()
        dato(f"Si hubieras tenido el equivalente a 100 en cada uno al inicio, hoy tendrías <b>{final.iloc[-1]:.0f}</b> "
             f"en {INDICADORES[final.index[-1]]} y <b>{final.iloc[0]:.0f}</b> en {INDICADORES[final.index[0]]}.")
    diarios = [c for c in ancha.columns if c in DIARIOS]
    if len(diarios) >= 2:
        st.subheader("¿Se mueven juntos? Correlación")
        corr = ancha[diarios].pct_change().corr()
        nombres = [INDICADORES[c].split(" (")[0] for c in diarios]
        fig, ax = plt.subplots(figsize=(6, 4.5))
        im = ax.imshow(corr, cmap="RdBu_r", vmin=-1, vmax=1)
        ax.set_xticks(range(len(diarios)), nombres, rotation=30, ha="right")
        ax.set_yticks(range(len(diarios)), nombres)
        ax.grid(False)
        for i in range(len(diarios)):
            for j in range(len(diarios)):
                ax.text(j, i, f"{corr.iloc[i, j]:.2f}", ha="center", va="center")
        fig.colorbar(im)
        ax.set_title("Correlación de las variaciones diarias")
        st.pyplot(fig)
        st.caption("Cerca de 1: se mueven juntos. Cerca de -1: cuando uno sube el otro baja. Cerca de 0: no hay relación.")

with tab3:  # promedios por año y por mes
    ind3 = st.selectbox("Indicador", elegidos, format_func=lambda x: INDICADORES[x], key="ind3")
    d3 = df[df["indicador"] == ind3]
    col_a, col_b = st.columns(2)
    por_anio = d3.groupby("anio")["valor"].mean()
    fig, ax = plt.subplots(figsize=(6, 4))
    barras = ax.bar(por_anio.index.astype(str), por_anio.values, color=AZUL)
    ax.bar_label(barras, labels=[num(v, 1) for v in por_anio.values], fontsize=8)
    ax.set_title("Promedio anual")
    col_a.pyplot(fig)
    tabla_mes = d3.pivot_table(index="mes", columns="anio", values="valor", aggfunc="mean")
    fig, ax = plt.subplots(figsize=(6, 4))
    for anio in tabla_mes.columns:
        ax.plot([MESES[m - 1] for m in tabla_mes.index], tabla_mes[anio], marker="o", label=str(anio))
    ax.set_title("Promedio de cada mes, por año")
    ax.legend()
    col_b.pyplot(fig)
    st.dataframe(tabla_mes.rename(index=lambda m: MESES[m - 1]).style.format(num).background_gradient(cmap="Blues"))

with tab4:  # tabla resumen
    st.subheader("Resumen estadístico del período elegido")
    tabla = resumen(df)
    st.dataframe(tabla.style.format({c: num for c in ["Primer valor", "Último valor", "Variación %",
                                                      "Cambio (puntos)", "Mínimo", "Máximo", "Promedio"]},
                                    na_rep="-"))
    variaciones = tabla["Variación %"].dropna().sort_values()
    if not variaciones.empty:
        fig, ax = plt.subplots(figsize=(10, 0.5 * len(variaciones) + 1.5))
        barras = ax.barh(variaciones.index, variaciones.values,
                         color=[ROJO if v < 0 else VERDE for v in variaciones.values])
        ax.bar_label(barras, labels=[f" {v:+.1f}%" for v in variaciones.values])
        ax.axvline(0, color="black", linewidth=0.8)
        ax.set_title("Variación % en el período")
        st.pyplot(fig)
        dato(f"El que más subió fue <b>{variaciones.idxmax()}</b> ({variaciones.max():+.1f}%) y el que menos "
             f"fue <b>{variaciones.idxmin()}</b> ({variaciones.min():+.1f}%).")

with tab5:  # conversor, usa los valores de hoy que trae la API
    st.subheader("Conversor con los valores de hoy")
    monedas = {"Pesos chilenos (CLP)": 1, "Dólar (USD)": hoy["dolar"]["valor"], "Euro (EUR)": hoy["euro"]["valor"],
               "UF": hoy["uf"]["valor"], "UTM": hoy["utm"]["valor"]}
    c1, c2, c3 = st.columns(3)
    monto = c1.number_input("Monto", min_value=0.0, value=100.0, step=10.0)
    origen = c2.selectbox("De", list(monedas), index=1)
    destino = c3.selectbox("A", list(monedas), index=0)
    resultado = monto * monedas[origen] / monedas[destino]
    st.metric(f"{num(monto)} {origen} equivalen a", f"{num(resultado)} {destino}")
    st.caption(f"Valores del {hoy['dolar']['fecha'][:10]} entregados por la API.")

with tab6:  # tabla con los datos y boton para descargar
    st.subheader("Datos obtenidos de la API")
    st.write(f"{num(len(df), 0)} registros. Ejemplo de consulta: `GET {URL_API}/{elegidos[0]}/{hasta}`")
    st.dataframe(df[["fecha", "nombre", "valor", "unidad"]], hide_index=True)
    st.download_button("Descargar CSV", df.to_csv(index=False).encode("utf-8-sig"), "indicadores.csv", "text/csv")
    with st.expander("Ver respuesta JSON de la API (valores de hoy)"):
        st.json(hoy)
