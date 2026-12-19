"""Logique métier du projet « Suivi de flotte et contrôle du carburant » (sans interface)."""
import numpy as np
import pandas as pd

REQUISES = ["Date", "Immatriculation", "Type_vehicule", "Zone", "Km_parcourus", "Litres", "Montant_FCFA"]
OPTIONNELLES = ["Chauffeur", "Station"]


def fcfa(n):
    return f"{int(round(n)):,}".replace(",", " ") + " FCFA"


def preparer(df):
    """Nettoie les données brutes. Retourne (df, infos)."""
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    manquantes = [c for c in REQUISES if c not in df.columns]
    if manquantes:
        raise ValueError("Colonnes manquantes : " + ", ".join(manquantes))
    for c in OPTIONNELLES:
        if c not in df.columns:
            df[c] = "Non renseigné"
        df[c] = df[c].astype("string").str.strip().fillna("Non renseigné").astype(str)
    for c in ["Immatriculation", "Type_vehicule", "Zone"]:
        df[c] = df[c].astype("string").str.strip().astype(str)
    df["Date"] = pd.to_datetime(df["Date"], dayfirst=True, errors="coerce")
    for c in ["Km_parcourus", "Litres", "Montant_FCFA"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[REQUISES + OPTIONNELLES]
    avant = len(df)
    df = df.drop_duplicates()
    doublons = avant - len(df)
    sans_date = int(df["Date"].isna().sum())
    df = df.dropna(subset=["Date"]).reset_index(drop=True)
    infos = {"doublons": doublons, "sans_date": sans_date}
    return df, infos


def calculer_conso(df):
    """Consommation en L/100 km et référence = médiane par type de véhicule."""
    df = df.copy()
    valide = df["Litres"].gt(0) & df["Km_parcourus"].gt(0)
    df["conso_100"] = np.where(valide, df["Litres"] / df["Km_parcourus"] * 100, np.nan)
    df["conso_ref"] = df.groupby("Type_vehicule")["conso_100"].transform("median")
    df["ecart_pct"] = (df["conso_100"] / df["conso_ref"] - 1) * 100
    df["Mois"] = df["Date"].dt.to_period("M").dt.to_timestamp()
    return df


def detecter(df, seuil_pct):
    """Alerte si la consommation dépasse la médiane du type de plus de seuil_pct %."""
    df = df.copy()
    df["alerte"] = df["ecart_pct"] > seuil_pct
    attendus = df["Km_parcourus"] * df["conso_ref"] / 100
    prix = (df["Montant_FCFA"] / df["Litres"]).replace([np.inf, -np.inf], np.nan)
    surcout = ((df["Litres"] - attendus) * prix).fillna(0)
    df["surcout_fcfa"] = np.where(df["alerte"], surcout, 0.0)
    df["Statut"] = np.where(df["alerte"], "Alerte", "Normal")
    return df


def synthese_vehicules(df):
    g = df.groupby(["Immatriculation", "Type_vehicule"]).agg(
        Zone=("Zone", "first"), Pleins=("Date", "count"), Litres=("Litres", "sum"),
        Km=("Km_parcourus", "sum"), Cout_FCFA=("Montant_FCFA", "sum"),
        Conso_moy=("conso_100", "mean"), Alertes=("alerte", "sum"),
        Surcout_FCFA=("surcout_fcfa", "sum"),
    ).reset_index()
    g["Risque"] = np.where(g["Alertes"] >= 2, "Élevé", np.where(g["Alertes"] == 1, "Moyen", "Faible"))
    return g.sort_values(["Surcout_FCFA", "Alertes"], ascending=False).reset_index(drop=True)


def conso_globale(df):
    v = df.dropna(subset=["conso_100"])
    return v["Litres"].sum() / v["Km_parcourus"].sum() * 100 if len(v) else float("nan")


def recommandations(df, synth, seuil):
    """Recommandations rédigées à partir des résultats."""
    recs = []
    n = int(df["alerte"].sum())
    cout = df["Montant_FCFA"].sum()
    inutilisables = int(df["conso_100"].isna().sum())
    if n == 0:
        recs.append(f"Aucun plein ne dépasse la consommation normale de plus de {seuil} % sur la période filtrée. Continuer le suivi mensuel.")
    else:
        surcout = df["surcout_fcfa"].sum()
        part = surcout / cout * 100 if cout else 0
        recs.append(
            f"**Traiter en priorité les {n} pleins en alerte.** Ils dépassent la consommation normale de plus de {seuil} %. "
            f"Le surcoût estimé est de {fcfa(surcout)}, soit {part:.1f} % des dépenses de carburant de la période."
        )
        top = synth[synth["Alertes"] > 0].head(3)
        if len(top):
            liste = ", ".join(f"{r.Immatriculation} ({int(r.Alertes)} alerte(s), {fcfa(r.Surcout_FCFA)})" for r in top.itertuples())
            recs.append(f"**Contrôler d'abord ces véhicules :** {liste}. Vérifier jauge, état technique, trajets réellement effectués et correspondance avec les données GPS.")
        stations = df[df["alerte"] & (df["Station"] != "Non renseigné")].groupby("Station").size().sort_values(ascending=False)
        net = len(stations) > 0 and stations.iloc[0] >= 3 and stations.iloc[0] / n >= 0.3 \
            and (len(stations) == 1 or stations.iloc[0] > stations.iloc[1])
        if net:
            recs.append(f"**Examiner la station « {stations.index[0]} »** : elle concentre {int(stations.iloc[0])} pleins en alerte. Rapprocher les reçus et les heures de ravitaillement.")
    recs.append("**Rapprocher chaque plein de la position GPS** (heure et lieu du ravitaillement) et des capteurs de niveau, quand ils existent : c'est le moyen le plus fiable de confirmer un écart.")
    recs.append("**Mettre en place un seuil d'alerte mensuel** par type de véhicule, avec un rapport automatique envoyé au responsable de flotte.")
    if inutilisables:
        recs.append(f"**Fiabiliser la saisie :** {inutilisables} pleins n'ont pas de kilométrage ou de litres exploitables. Sans ces deux données, aucun contrôle n'est possible sur ces lignes.")
    return recs
