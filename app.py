"""Yoonu Data - Projet portfolio : Suivi de flotte et contrôle du carburant.

Lancer en local :  streamlit run app.py
Les données fournies sont FICTIVES. Tu peux importer ton propre fichier (mêmes colonnes).
"""
import base64
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
import streamlit.components.v1 as components

import fleet

VERT, GRIS, ROUGE = "#0F4C3A", "#8A8F94", "#B3261E"
RACINE = Path(__file__).parent
DONNEES = RACINE / "data" / "flotte_carburant_FICTIF.csv"

st.set_page_config(page_title="Yoonu Fleet - Carburant", page_icon="🚚", layout="wide")
components.html(
    "<script>const d=window.parent.document.documentElement;"
    "d.lang='fr';d.setAttribute('translate','no');</script>",
    height=0,
)


def logo_html():
    chemin = RACINE / "assets" / "logo.svg"
    if not chemin.exists():
        return ""
    b64 = base64.b64encode(chemin.read_bytes()).decode()
    return f'<img src="data:image/svg+xml;base64,{b64}" style="width:100%;border-radius:8px" alt="Yoonu Data">'


@st.cache_data
def charger_demo():
    return pd.read_csv(DONNEES, sep=";", encoding="utf-8-sig")


def lire_import(fichier):
    if fichier.name.lower().endswith((".xlsx", ".xls")):
        return pd.read_excel(fichier)
    contenu = fichier.getvalue()
    for enc in ("utf-8-sig", "latin-1"):
        try:
            import io
            return pd.read_csv(io.BytesIO(contenu), sep=None, engine="python", encoding=enc)
        except UnicodeDecodeError:
            continue
    raise ValueError("encodage illisible")


# ---------- Barre latérale ----------
if logo_html():
    st.sidebar.markdown(logo_html(), unsafe_allow_html=True)
st.sidebar.markdown("**Suivi de flotte et contrôle du carburant**")
import_ = st.sidebar.file_uploader("Importer mon fichier (optionnel)", type=["csv", "xlsx", "xls"])

try:
    brut = lire_import(import_) if import_ else charger_demo()
    df_prep, infos = fleet.preparer(brut)
except Exception as e:
    st.error(f"Fichier non utilisable : {e}")
    st.stop()
demo = import_ is None
df_tout = fleet.calculer_conso(df_prep)

st.sidebar.divider()
seuil = st.sidebar.slider("Seuil d'alerte (écart à la consommation normale, %)", 10, 100, 30, 5)
dmin, dmax = df_tout["Date"].min().date(), df_tout["Date"].max().date()
periode = st.sidebar.date_input("Période", value=(dmin, dmax), min_value=dmin, max_value=dmax)
zones = st.sidebar.multiselect("Zones", sorted(df_tout["Zone"].unique()))
types = st.sidebar.multiselect("Types de véhicule", sorted(df_tout["Type_vehicule"].unique()))

df = df_tout
if isinstance(periode, tuple) and len(periode) == 2:
    df = df[(df["Date"].dt.date >= periode[0]) & (df["Date"].dt.date <= periode[1])]
if zones:
    df = df[df["Zone"].isin(zones)]
if types:
    df = df[df["Type_vehicule"].isin(types)]
df = fleet.detecter(df, seuil)
if df.empty:
    st.warning("Aucune donnée pour ces filtres. Élargis la période, les zones ou les types de véhicule.")
    st.stop()
synth = fleet.synthese_vehicules(df)

# ---------- En-tête ----------
st.title("Suivi de flotte et contrôle du carburant")
if demo:
    st.info("Projet de démonstration Yoonu Data : toutes les données sont **fictives**.")
st.caption(f"{len(df)} pleins analysés. {infos['doublons']} doublon(s) retiré(s) à l'import.")

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Pleins", f"{len(df):,}".replace(",", " "))
k2.metric("Carburant acheté", f"{df['Litres'].sum():,.0f} L".replace(",", " "))
k3.metric("Dépense", fleet.fcfa(df["Montant_FCFA"].sum()))
k4.metric("Pleins en alerte", int(df["alerte"].sum()))
k5.metric("Surcoût estimé", fleet.fcfa(df["surcout_fcfa"].sum()))

t1, t2, t3, t4, t5 = st.tabs(["Vue d'ensemble", "Véhicules", "Alertes", "Recommandations", "Fiche projet"])

# ---------- Vue d'ensemble ----------
with t1:
    a, b = st.columns(2)
    mensuel = df.groupby("Mois")["Montant_FCFA"].sum().reset_index()
    f1 = px.line(mensuel, x="Mois", y="Montant_FCFA", markers=True, color_discrete_sequence=[VERT],
                 title="Dépense mensuelle de carburant (FCFA)")
    a.plotly_chart(f1)
    par_zone = df.groupby("Zone")["Montant_FCFA"].sum().sort_values(ascending=False).reset_index()
    f2 = px.bar(par_zone, x="Zone", y="Montant_FCFA", color_discrete_sequence=[GRIS],
                title="Dépense par zone (FCFA)")
    b.plotly_chart(f2)
    nuage = df.dropna(subset=["conso_100"])
    f3 = px.scatter(nuage, x="Km_parcourus", y="Litres", color="Statut",
                    color_discrete_map={"Normal": GRIS, "Alerte": ROUGE},
                    hover_data=["Immatriculation", "Type_vehicule", "Date"],
                    title="Litres achetés selon les km parcourus : les points rouges s'écartent de la normale")
    st.plotly_chart(f3)
    conso = fleet.conso_globale(df)
    st.caption(f"Consommation moyenne de la flotte : {conso:.1f} L/100 km (varie fortement selon le type de véhicule).")

# ---------- Véhicules ----------
with t2:
    top = synth.head(10)
    f4 = px.bar(top.sort_values("Surcout_FCFA"), x="Surcout_FCFA", y="Immatriculation", orientation="h",
                color="Risque", color_discrete_map={"Élevé": ROUGE, "Moyen": GRIS, "Faible": VERT},
                title="Les 10 véhicules au surcoût estimé le plus élevé (FCFA)")
    st.plotly_chart(f4)
    aff = synth.copy()
    for c in ["Litres", "Km", "Cout_FCFA", "Surcout_FCFA"]:
        aff[c] = aff[c].round(0)
    aff["Conso_moy"] = aff["Conso_moy"].round(1)
    st.dataframe(aff, hide_index=True)

# ---------- Alertes ----------
with t3:
    al = df[df["alerte"]].sort_values("surcout_fcfa", ascending=False)
    st.markdown(f"**{len(al)} plein(s) en alerte** (consommation supérieure de plus de {seuil} % à la médiane du type de véhicule).")
    st.caption("Une alerte n'est pas une preuve de vol : elle signale un écart à vérifier (erreur de saisie, kilométrage incomplet, usage particulier, panne ou détournement).")
    if al.empty:
        st.success("Aucune alerte avec ce seuil.")
    else:
        vue = al[["Date", "Immatriculation", "Type_vehicule", "Chauffeur", "Station", "Km_parcourus",
                  "Litres", "conso_100", "conso_ref", "ecart_pct", "surcout_fcfa"]].copy()
        vue["Date"] = vue["Date"].dt.strftime("%d/%m/%Y")
        vue = vue.round({"conso_100": 1, "conso_ref": 1, "ecart_pct": 0, "surcout_fcfa": 0})
        vue.columns = ["Date", "Véhicule", "Type", "Chauffeur", "Station", "Km", "Litres",
                       "Conso (L/100)", "Conso normale", "Écart %", "Surcoût FCFA"]
        st.dataframe(vue, hide_index=True)
        st.download_button("Télécharger les alertes (CSV)", vue.to_csv(index=False, sep=";").encode("utf-8-sig"),
                           file_name="alertes_carburant.csv", mime="text/csv")

# ---------- Recommandations ----------
with t4:
    st.subheader("Ce que nous recommandons au responsable de flotte")
    for i, r in enumerate(fleet.recommandations(df, synth, seuil), start=1):
        st.markdown(f"{i}. {r}")
    st.caption("Les recommandations sont générées à partir des résultats affichés et changent avec les filtres.")

# ---------- Fiche projet ----------
with t5:
    n_al, surcout = int(df["alerte"].sum()), df["surcout_fcfa"].sum()
    st.markdown(f"""
**Problème métier.** Une entreprise de transport dépense beaucoup en carburant et soupçonne des pertes (vol, fuites, erreurs de saisie), sans moyen simple de les repérer.

**Problématique analytique.** Comment repérer, à partir des pleins enregistrés, ceux dont la consommation s'écarte anormalement de la norme du type de véhicule, et estimer le surcoût en FCFA ?

**Données.** Journal de pleins de carburant **fictif** : date, véhicule, type, zone, chauffeur, station, kilomètres, litres, montant en FCFA. Défauts volontaires : doublons, valeurs manquantes, espaces parasites, dates en texte.

**Méthodologie.**
1. Nettoyage : doublons, espaces, dates, nombres.
2. Calcul de la consommation de chaque plein (litres ÷ km × 100).
3. Référence : médiane par type de véhicule (peu sensible aux valeurs extrêmes).
4. Alerte si l'écart dépasse le seuil choisi (30 % par défaut). Le surcoût est la part de litres au-dessus de la consommation normale, au prix payé.

**Outils.** Python, pandas, Plotly, Streamlit, GitHub.

**Résultats (filtres actuels).** {n_al} pleins en alerte, surcoût estimé de {fleet.fcfa(surcout)}.

**Limites.** La méthode ne voit que les écarts de consommation. Elle ne prouve rien sans rapprochement avec le GPS, les capteurs de niveau et les reçus. Les pleins sans kilométrage ou sans litres ne peuvent pas être contrôlés.
""")
