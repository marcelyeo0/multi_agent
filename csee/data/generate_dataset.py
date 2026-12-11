"""Générateur de fichiers Excel hétérogènes + vérité terrain (P1).

Produit, pour un profil (csee | michelin) :
  data/raw/<profil>/*.xlsx              5 fichiers de suivi, un par responsable de lot,
                                        chacun avec ses pièges de format ;
  data/ground_truth/<profil>/consolidated.csv   les tâches propres au schéma commun ;
  data/ground_truth/<profil>/kpis.json          les KPI attendus ;
  data/ground_truth/<profil>/mapping.json       colonne source -> champ attendu.

La génération est reproductible octet pour octet (seed fixe, horodatages figés).

Usage (PowerShell) :
  python data\\generate_dataset.py --profile csee
  python data\\generate_dataset.py --profile all --check-hash
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import random
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

ROOT = Path(__file__).resolve().parent
SEED = 42
DATE_STATUT = date(2026, 12, 11)          # date de statut commune à tous les fichiers
FIXED_TS = datetime(2026, 12, 10, 18, 0)  # horodatage figé (reproductibilité)
SCHEMA_FIELDS = [
    "id_tache", "id_lot", "lot", "tache", "responsable", "date_debut_prevue",
    "date_fin_prevue", "date_fin_reelle", "avancement_pct", "charge_prevue_h",
    "charge_consommee_h", "statut", "commentaire",
]

# --------------------------------------------------------------------------
# Profils : seuls les libellés changent, les structures de fichiers sont identiques
# --------------------------------------------------------------------------
PROFILES = {
    "csee": {
        "projet": "Resignalisation ligne fictive L42",
        "lots": [
            ("INS", "Installation", "Suivi_Installation_v3.xlsx",
             ["Pose des chemins de câbles", "Tirage câbles signalisation", "Montage armoires PRS",
              "Raccordement postes", "Pose balises", "Installation signaux lumineux",
              "Pose compteurs d'essieux", "Mise à la terre", "Réception travaux installation"],
             ["A. Martin", "B. Durand", "C. Lefèvre"]),
            ("EUS", "Essais usine", "Planning_Essais_Usine.xlsx",
             ["Préparation banc d'essai", "Essais unitaires calculateur", "Essais d'interface E/S",
              "Tests logiciel enclenchement", "Essais CEM", "Essais climatiques",
              "Revue résultats essais", "Essais de non-régression", "PV de recette usine"],
             ["D. Moreau", "E. Girard", "F. Bonnet"]),
            ("ESI", "Essais site", "Essais_site_suivi.xlsx",
             ["Essais de continuité câblage", "Contrôle isolement", "Essais signaux",
              "Essais itinéraires", "Essais circuits de voie", "Essais interface poste",
              "Essais nuit voie fermée", "Levée des réserves", "PV essais site"],
             ["G. Roux", "H. Fontaine", "I. Chevalier"]),
            ("MES", "Mise en service", "MES_tableau_de_bord.xlsx",
             ["Plan de mise en service", "Formation exploitants", "Marche à blanc",
              "Essais dynamiques train", "Basculement nuit", "Suivi post-MES",
              "Mise à jour configuration", "Retour d'expérience", "Autorisation de mise en service"],
             ["J. Lambert", "K. Faure", "L. Mercier"]),
            ("DOC", "Documentation", "Livrables_Documentation.xlsx",
             ["Dossier de conception", "Plans de câblage", "Manuel d'exploitation",
              "Manuel de maintenance", "Dossier de sécurité", "Plan de tests",
              "Dossier des ouvrages exécutés", "Notes de calcul", "Dossier de recette"],
             ["M. Blanc", "N. Guérin", "O. Perrin"]),
        ],
        "headers": {},  # en-têtes par défaut
    },
    "michelin": {
        "projet": "Nouvelle ligne atelier fictive A7",
        "lots": [
            ("MON", "Montage ligne", "Suivi_Montage_ligne.xlsx",
             ["Implantation îlot", "Pose convoyeur", "Montage robot de manutention",
              "Raccordement pneumatique", "Raccordement électrique", "Installation capteurs",
              "Carters de sécurité", "Mise à niveau dalle", "Réception mécanique"],
             ["P. Arnaud", "Q. Barbier", "R. Colin"]),
            ("ESS", "Essais machine", "Planning_Essais_Machine.xlsx",
             ["Essais à vide presse", "Réglage cycle de cuisson", "Tests automate",
              "Essais sécurité machine", "Essais IHM", "Calibration capteurs",
              "Essais en charge", "Essais d'endurance", "PV essais machine"],
             ["S. David", "T. Even", "U. Fabre"]),
            ("QUA", "Qualification process", "Qualification_process_suivi.xlsx",
             ["Capabilité machine Cmk", "Plan de surveillance", "AMDEC process",
              "Essais pièces type", "Validation gamme", "Contrôle dimensionnel",
              "Validation laboratoire", "Audit poste", "Qualification finale"],
             ["V. Gauthier", "W. Henry", "X. Jacob"]),
            ("DEM", "Démarrage production", "Demarrage_production_tableau.xlsx",
             ["Formation opérateurs", "Montée en cadence", "Série pilote",
              "Réglage TRS", "Gestion des rebuts", "Passage en 3x8",
              "Suivi TRS", "Retour d'expérience", "Libération production"],
             ["Y. Klein", "Z. Leroy", "A. Masson"]),
            ("DOC", "Documentation atelier", "Livrables_Documentation_atelier.xlsx",
             ["Instructions de travail", "Standards au poste", "Fiches maintenance",
              "Gamme de fabrication", "Plan de contrôle", "Fiches sécurité",
              "Manuel machine", "Dossier 5S", "Dossier de qualification"],
             ["B. Noël", "C. Olivier", "D. Picard"]),
        ],
        # vocabulaire atelier sur quelques en-têtes
        "headers": {"Tâche": "Opération", "Pilote": "Technicien", "Intitulé": "Opération",
                    "Site": "Atelier", "Libellé": "Opération"},
    },
}

# Fenêtres de planification et facteur de performance par position de lot
LOT_WINDOWS = [
    (date(2026, 9, 1), date(2026, 12, 20), 1.00),
    (date(2026, 9, 15), date(2027, 1, 10), 0.97),
    (date(2026, 10, 20), date(2027, 2, 1), 0.62),   # lot volontairement en retard (SPI < 0,9)
    (date(2026, 11, 16), date(2027, 3, 1), 0.92),
    (date(2026, 9, 1), date(2027, 2, 15), 0.88),
]

COMMENTS = ["Attente matériel fournisseur", "RAS", "Réserve mineure à lever",
            "Coordination avec l'exploitant", "Ressource partagée avec un autre lot",
            "Validation client en attente", None, None, None, None]


@dataclass
class Task:
    """Tâche propre, conforme au schéma commun (vérité terrain)."""
    id_tache: str
    id_lot: str
    lot: str
    tache: str
    responsable: str
    date_debut_prevue: date
    date_fin_prevue: date
    date_fin_reelle: date | None
    avancement_pct: int
    charge_prevue_h: int
    charge_consommee_h: int
    statut: str
    commentaire: str | None
    num: int = field(default=0, repr=False)


# --------------------------------------------------------------------------
# Génération des tâches
# --------------------------------------------------------------------------
def make_tasks(rng: random.Random, lot_idx: int, code: str, label: str,
               names: list[str], people: list[str]) -> list[Task]:
    """Génère 9 tâches cohérentes avec la date de statut et la performance du lot."""
    w_start, w_end, perf = LOT_WINDOWS[lot_idx]
    span = (w_end - w_start).days
    tasks = []
    for k, name in enumerate(names):
        start = w_start + timedelta(days=int(k * span / 11) + rng.randint(0, 4))
        end = start + timedelta(days=rng.randint(12, 35))
        charge = rng.choice(range(16, 168, 8))
        # responsables groupés par blocs de 3 (utile pour les cellules fusionnées)
        resp = people[min(k // 3, len(people) - 1)]
        fin_reelle = None
        if end <= DATE_STATUT and rng.random() < perf - 0.05:
            statut, avct = "termine", 100
            fin_reelle = min(end + timedelta(days=rng.randint(-3, 8)), DATE_STATUT)
            fin_reelle = max(fin_reelle, start + timedelta(days=1))
            conso = round(charge * rng.uniform(0.9, 1.25))
        elif end <= DATE_STATUT:
            statut, avct = "en_cours", int(5 * round(rng.uniform(60, 95) * perf / 5))
            conso = round(charge * avct / 100 * rng.uniform(0.9, 1.3))
        elif start <= DATE_STATUT:
            prevu = (DATE_STATUT - start).days / (end - start).days
            avct = int(max(5, min(95, round(prevu * perf * rng.uniform(0.85, 1.1) * 20) * 5)))
            statut = "en_cours"
            conso = round(charge * avct / 100 * rng.uniform(0.85, 1.3))
        else:
            statut, avct, conso = "a_faire", 0, 0
        tasks.append(Task(f"{code}-{k + 1:03d}", code, label, name, resp, start, end,
                          fin_reelle, avct, charge, conso, statut, rng.choice(COMMENTS), k + 1))
    # une tâche bloquée dans le 4e lot (Mise en service / Démarrage)
    if lot_idx == 3:
        for t in tasks:
            if t.statut == "en_cours":
                t.statut, t.commentaire = "bloque", "Bloqué : autorisation d'accès voie / ligne"
                break
    return tasks


# --------------------------------------------------------------------------
# Calcul de la vérité terrain (implémentation indépendante de pilotage.agents.kpi)
# --------------------------------------------------------------------------
def planned_fraction(t: Task) -> float:
    """Part du travail qui devrait être faite à la date de statut (linéaire)."""
    total = (t.date_fin_prevue - t.date_debut_prevue).days
    done = (DATE_STATUT - t.date_debut_prevue).days
    return max(0.0, min(1.0, done / total))


def compute_kpis(tasks: list[Task], lots: list[tuple]) -> dict:
    """KPI attendus : avancement pondéré, SPI, retards, lots à risque, écart de charge."""
    def agg(ts):
        prevue = math.fsum(t.charge_prevue_h for t in ts)
        conso = math.fsum(t.charge_consommee_h for t in ts)
        ev = math.fsum(t.charge_prevue_h * t.avancement_pct / 100 for t in ts)
        pv = math.fsum(t.charge_prevue_h * planned_fraction(t) for t in ts)
        late = [t for t in ts if t.statut != "termine" and t.date_fin_prevue < DATE_STATUT]
        return {
            "nb_taches": len(ts),
            "avancement_pondere_pct": round(100 * ev / prevue, 1),
            "spi": round(ev / pv, 2) if pv else None,
            "ev_h": round(ev, 1),
            "pv_h": round(pv, 1),
            "charge_prevue_h": round(prevue, 1),
            "charge_consommee_h": round(conso, 1),
            "ecart_charge_h": round(conso - ev, 1),
            "nb_taches_en_retard": len(late),
        }

    out = {"date_statut": DATE_STATUT.isoformat(), "seuil_spi_risque": 0.9,
           "global": agg(tasks), "lots": {}}
    for code, label, *_ in lots:
        d = agg([t for t in tasks if t.id_lot == code])
        d["lot"] = label
        d["a_risque"] = d["spi"] is not None and d["spi"] < 0.9
        out["lots"][code] = d
    out["lots_a_risque"] = [c for c, d in out["lots"].items() if d["a_risque"]]
    late = sorted((t for t in tasks if t.statut != "termine" and t.date_fin_prevue < DATE_STATUT),
                  key=lambda t: t.id_tache)
    out["taches_en_retard"] = [{
        "id_tache": t.id_tache, "id_lot": t.id_lot, "tache": t.tache,
        "responsable": t.responsable, "date_fin_prevue": t.date_fin_prevue.isoformat(),
        "retard_j": (DATE_STATUT - t.date_fin_prevue).days, "avancement_pct": float(t.avancement_pct),
    } for t in late]
    return out


# --------------------------------------------------------------------------
# Écriture des 5 formats hétérogènes
# --------------------------------------------------------------------------
FR = "%d/%m/%Y"
HEAD_FILL = PatternFill("solid", fgColor="DDE3EA")
BOLD = Font(bold=True)


def h(profile: dict, text: str) -> str:
    """Applique le vocabulaire du profil à un en-tête."""
    return profile["headers"].get(text, text)


def style_header(ws, row: int, ncol: int) -> None:
    for c in range(1, ncol + 1):
        cell = ws.cell(row=row, column=c)
        cell.font, cell.fill = BOLD, HEAD_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def write_layout_a(wb, profile, tasks):
    """Format A : en-têtes FR en ligne 1, dates texte FR, avancement en % entier."""
    ws = wb.active
    ws.title = "Suivi"
    cols = [("Réf.", "id_tache"), (h(profile, "Tâche"), "tache"), (h(profile, "Pilote"), "responsable"),
            ("Début prévu", "date_debut_prevue"), ("Fin prévue", "date_fin_prevue"),
            ("Fin réelle", "date_fin_reelle"), ("% réalisé", "avancement_pct"),
            ("Heures prévues", "charge_prevue_h"), ("Heures passées", "charge_consommee_h"),
            ("État", "statut"), ("Remarques", "commentaire")]
    vocab = {"a_faire": "À faire", "en_cours": "En cours", "termine": "Terminé", "bloque": "Bloqué"}
    ws.append([c for c, _ in cols])
    style_header(ws, 1, len(cols))
    for t in tasks:
        ws.append([t.id_tache, t.tache, t.responsable, t.date_debut_prevue.strftime(FR),
                   t.date_fin_prevue.strftime(FR),
                   t.date_fin_reelle.strftime(FR) if t.date_fin_reelle else "",
                   t.avancement_pct, t.charge_prevue_h, t.charge_consommee_h,
                   vocab[t.statut], t.commentaire])
    return {c: f for c, f in cols}


def write_layout_b(wb, profile, tasks, code, label, people):
    """Format B : 3 onglets, titre au-dessus (en-tête ligne 4), en-têtes anglais,
    vraies dates Excel, avancement en fraction, colonne en trop, ligne TOTAL."""
    ws0 = wb.active
    ws0.title = "Lisez-moi"
    ws0["A1"] = "Fichier de suivi du lot. Ne pas modifier la structure."
    ws0["A2"] = "Onglet Planning : avancement ; onglet Synthèse : indicateurs."
    ws = wb.create_sheet("Planning")
    ws["A1"] = f"Suivi {label} — mise à jour {(DATE_STATUT - timedelta(days=1)).strftime(FR)}"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = f"Responsable de lot : {people[0]}"
    cols = [("ID", "id_tache"), ("Task", "tache"), ("Owner", "responsable"),
            ("Planned start", "date_debut_prevue"), ("Planned end", "date_fin_prevue"),
            ("Actual end", "date_fin_reelle"), ("Progress", "avancement_pct"),
            ("Planned effort (h)", "charge_prevue_h"), ("Actual effort (h)", "charge_consommee_h"),
            ("Status", "statut"), ("Comment", "commentaire"), ("Priority", None)]
    vocab = {"a_faire": "Not started", "en_cours": "In progress", "termine": "Done", "bloque": "Blocked"}
    for j, (c, _) in enumerate(cols, start=1):
        ws.cell(row=4, column=j, value=c)
    style_header(ws, 4, len(cols))
    r = 5
    for t in tasks:
        vals = [f"{code}/{t.num}", t.tache, t.responsable,
                datetime.combine(t.date_debut_prevue, datetime.min.time()),
                datetime.combine(t.date_fin_prevue, datetime.min.time()),
                datetime.combine(t.date_fin_reelle, datetime.min.time()) if t.date_fin_reelle else None,
                t.avancement_pct / 100, t.charge_prevue_h, t.charge_consommee_h,
                vocab[t.statut], t.commentaire, ["Haute", "Normale", "Basse"][t.num % 3]]
        for j, v in enumerate(vals, start=1):
            cell = ws.cell(row=r, column=j, value=v)
            if j in (4, 5, 6) and v is not None:
                cell.number_format = "dd/mm/yyyy"
            if j == 7:
                cell.number_format = "0%"
        r += 1
    ws.cell(row=r, column=1, value="TOTAL").font = BOLD
    ws.cell(row=r, column=8, value=sum(t.charge_prevue_h for t in tasks))
    ws.cell(row=r, column=9, value=sum(t.charge_consommee_h for t in tasks))
    ws2 = wb.create_sheet("Synthèse")
    ws2["A1"], ws2["B1"] = "Nb tâches", len(tasks)
    ws2["A2"], ws2["B2"] = "Statut", "Voir planning"
    return {c: f for c, f in cols}


def write_layout_c(wb, profile, tasks, code, aberrant: Task):
    """Format C : en-tête sur 2 lignes avec cellules fusionnées, responsable fusionné
    verticalement, dates ISO texte, avancement « 45 % » en texte, 1 ligne aberrante."""
    ws = wb.active
    ws.title = "Essais" if profile is PROFILES["csee"] else "Suivi"
    top = ["N°", h(profile, "Intitulé"), "Responsable", "Planning", None, None,
           "Avancement", "Charge (h)", None, "Statut", "Commentaire"]
    sub = [None, None, None, "Début", "Fin", "Fin réelle", None, "Prévue", "Consommée", None, None]
    for j, v in enumerate(top, start=1):
        ws.cell(row=1, column=j, value=v)
    for j, v in enumerate(sub, start=1):
        ws.cell(row=2, column=j, value=v)
    for col in "ABCGJK":
        ws.merge_cells(f"{col}1:{col}2")
    ws.merge_cells("D1:F1")
    ws.merge_cells("H1:I1")
    style_header(ws, 1, 11)
    style_header(ws, 2, 11)
    vocab = {"a_faire": "à faire", "en_cours": "en cours", "termine": "terminé", "bloque": "bloqué"}
    rows = tasks + [aberrant]
    r0 = 3
    for i, t in enumerate(rows):
        r = r0 + i
        vals = [f"{code[:2]}-{t.num:02d}", t.tache, t.responsable, t.date_debut_prevue.isoformat(),
                t.date_fin_prevue.isoformat(),
                t.date_fin_reelle.isoformat() if t.date_fin_reelle else None,
                f"{t.avancement_pct} %", t.charge_prevue_h, t.charge_consommee_h,
                vocab[t.statut], t.commentaire]
        for j, v in enumerate(vals, start=1):
            ws.cell(row=r, column=j, value=v)
    # fusion verticale des responsables consécutifs identiques
    start = 0
    for i in range(1, len(rows) + 1):
        if i == len(rows) or rows[i].responsable != rows[start].responsable:
            if i - start > 1:
                ws.merge_cells(start_row=r0 + start, start_column=3, end_row=r0 + i - 1, end_column=3)
            start = i
    flat = ["N°", h(profile, "Intitulé"), "Responsable", "Planning Début", "Planning Fin",
            "Planning Fin réelle", "Avancement", "Charge (h) Prévue", "Charge (h) Consommée",
            "Statut", "Commentaire"]
    fields = ["id_tache", "tache", "responsable", "date_debut_prevue", "date_fin_prevue",
              "date_fin_reelle", "avancement_pct", "charge_prevue_h", "charge_consommee_h",
              "statut", "commentaire"]
    return dict(zip(flat, fields))


def write_layout_d(wb, profile, tasks, code):
    """Format D : 1er onglet vide, en-têtes abrégés, dates FR et ISO mélangées,
    avancement en fraction, colonne en trop."""
    wb.active.title = "Feuil1"
    ws = wb.create_sheet(f"{code}_2026")
    cols = [("N°", "id_tache"), (h(profile, "Libellé"), "tache"), ("Resp.", "responsable"),
            (h(profile, "Site"), None), ("Déb. prév.", "date_debut_prevue"),
            ("Fin prév.", "date_fin_prevue"), ("Fin réal.", "date_fin_reelle"),
            ("Avct", "avancement_pct"), ("Ch. prév.", "charge_prevue_h"),
            ("Ch. cons.", "charge_consommee_h"), ("Statut", "statut"), ("Obs.", "commentaire")]
    vocab = {"a_faire": "Planifié", "en_cours": "Démarré", "termine": "Clos", "bloque": "En attente"}
    ws.append([c for c, _ in cols])
    style_header(ws, 1, len(cols))
    for t in tasks:
        fmt = (lambda d: d.strftime(FR)) if t.num % 2 else (lambda d: d.isoformat())
        ws.append([f"{code} {t.num}", t.tache, t.responsable, ["Nord", "Sud"][t.num % 2],
                   fmt(t.date_debut_prevue), fmt(t.date_fin_prevue),
                   fmt(t.date_fin_reelle) if t.date_fin_reelle else None,
                   t.avancement_pct / 100, t.charge_prevue_h, t.charge_consommee_h,
                   vocab[t.statut], t.commentaire])
    return {c: f for c, f in cols}


def write_layout_e(wb, profile, tasks, code, label, projet):
    """Format E : 2 lignes de titre (en-tête ligne 3), vraies dates, colonne Version en trop."""
    ws = wb.active
    ws.title = "Documents"
    ws["A1"] = "LIVRABLES"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = f"Projet : {projet} — Lot {label}"
    cols = [("Code doc", "id_tache"), ("Livrable", "tache"), ("Rédacteur", "responsable"),
            ("Date début", "date_debut_prevue"), ("Date cible", "date_fin_prevue"),
            ("Date livraison", "date_fin_reelle"), ("Avancement (%)", "avancement_pct"),
            ("Budget (h)", "charge_prevue_h"), ("Réalisé (h)", "charge_consommee_h"),
            ("Version", None), ("État doc", "statut"), ("Commentaires", "commentaire")]
    vocab = {"a_faire": "Non démarré", "en_cours": "En rédaction", "termine": "Livré", "bloque": "Bloqué"}
    for j, (c, _) in enumerate(cols, start=1):
        ws.cell(row=3, column=j, value=c)
    style_header(ws, 3, len(cols))
    for i, t in enumerate(tasks):
        r = 4 + i
        vals = [f"{code}-{t.num:04d}", t.tache, t.responsable,
                datetime.combine(t.date_debut_prevue, datetime.min.time()),
                datetime.combine(t.date_fin_prevue, datetime.min.time()),
                datetime.combine(t.date_fin_reelle, datetime.min.time()) if t.date_fin_reelle else None,
                t.avancement_pct, t.charge_prevue_h, t.charge_consommee_h,
                f"v{1 + t.num % 3}.{t.num % 4}", vocab[t.statut], t.commentaire]
        for j, v in enumerate(vals, start=1):
            cell = ws.cell(row=r, column=j, value=v)
            if j in (4, 5, 6) and v is not None:
                cell.number_format = "dd/mm/yyyy"
    return {c: f for c, f in cols}


def save_deterministic(wb: Workbook, path: Path) -> None:
    """Sauvegarde puis réécrit le zip avec des dates figées : même octets à chaque run."""
    wb.properties.creator = "generate_dataset.py"
    wb.properties.created = FIXED_TS
    wb.properties.modified = FIXED_TS
    buf = io.BytesIO()
    wb.save(buf)
    src = zipfile.ZipFile(io.BytesIO(buf.getvalue()))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for name in sorted(src.namelist()):
            data = src.read(name)
            if name == "docProps/core.xml":
                # openpyxl force « modified » à maintenant : on le refige
                import re
                data = re.sub(rb"<dcterms:modified[^>]*>[^<]*</dcterms:modified>",
                              b'<dcterms:modified xsi:type="dcterms:W3CDTF">2026-12-10T18:00:00Z'
                              b"</dcterms:modified>", data)
            info = zipfile.ZipInfo(name, date_time=FIXED_TS.timetuple()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            dst.writestr(info, data)
    path.write_bytes(out.getvalue())


# --------------------------------------------------------------------------
# Programme principal
# --------------------------------------------------------------------------
def generate(profile_name: str, out_root: Path = ROOT) -> dict:
    """Génère fichiers + vérité terrain pour un profil ; renvoie un résumé."""
    profile = PROFILES[profile_name]
    rng = random.Random(f"{SEED}-{profile_name}")
    raw_dir = out_root / "raw" / profile_name
    gt_dir = out_root / "ground_truth" / profile_name
    raw_dir.mkdir(parents=True, exist_ok=True)
    gt_dir.mkdir(parents=True, exist_ok=True)

    all_tasks: list[Task] = []
    mapping: dict[str, dict] = {}
    anomalies = []
    for idx, (code, label, fname, names, people) in enumerate(profile["lots"]):
        tasks = make_tasks(rng, idx, code, label, names, people)
        all_tasks += tasks
        wb = Workbook()
        if idx == 0:
            cols = write_layout_a(wb, profile, tasks)
        elif idx == 1:
            cols = write_layout_b(wb, profile, tasks, code, label, people)
        elif idx == 2:
            # ligne aberrante : avancement 180 % et charge consommée délirante
            ab = Task(f"{code}-010", code, label, "Essais complémentaires" if profile_name == "csee"
                      else "Essais complémentaires ligne", people[2], date(2026, 11, 2),
                      date(2026, 11, 20), None, 180, 40, 950, "en_cours",
                      "Saisie à vérifier", 10)
            cols = write_layout_c(wb, profile, tasks, code, ab)
            anomalies.append({"id_tache": ab.id_tache, "fichier": fname,
                              "raison": "avancement_pct hors [0, 100] et charge consommée > 3x prévue"})
        elif idx == 3:
            cols = write_layout_d(wb, profile, tasks, code)
        else:
            cols = write_layout_e(wb, profile, tasks, code, label, profile["projet"])
        save_deterministic(wb, raw_dir / fname)
        mapping[fname] = {"id_lot": code, "lot": label, "colonnes": cols}

    # vérité terrain
    all_tasks.sort(key=lambda t: t.id_tache)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(SCHEMA_FIELDS)
    for t in all_tasks:
        w.writerow([t.id_tache, t.id_lot, t.lot, t.tache, t.responsable,
                    t.date_debut_prevue.isoformat(), t.date_fin_prevue.isoformat(),
                    t.date_fin_reelle.isoformat() if t.date_fin_reelle else "",
                    float(t.avancement_pct), float(t.charge_prevue_h), float(t.charge_consommee_h),
                    t.statut, t.commentaire or ""])
    (gt_dir / "consolidated.csv").write_bytes(buf.getvalue().encode("utf-8"))
    kpis = compute_kpis(all_tasks, profile["lots"])
    kpis["profil"] = profile_name
    kpis["projet"] = profile["projet"]
    kpis["anomalies"] = anomalies
    dump = lambda o: (json.dumps(o, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    (gt_dir / "kpis.json").write_bytes(dump(kpis))
    (gt_dir / "mapping.json").write_bytes(dump(mapping))
    return {"profil": profile_name, "fichiers": len(profile["lots"]), "taches": len(all_tasks),
            "anomalies": len(anomalies), "hash": dataset_hash(out_root, profile_name)}


def dataset_hash(out_root: Path, profile_name: str) -> str:
    """SHA-256 de tous les fichiers générés d'un profil (bruts + vérité terrain)."""
    hsh = hashlib.sha256()
    for d in (out_root / "raw" / profile_name, out_root / "ground_truth" / profile_name):
        for p in sorted(d.iterdir()):
            if p.is_file():
                hsh.update(p.name.encode())
                hsh.update(p.read_bytes())
    return hsh.hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--profile", default="all", choices=["csee", "michelin", "all"])
    ap.add_argument("--check-hash", action="store_true", help="génère 2 fois et compare les hash")
    args = ap.parse_args()
    names = ["csee", "michelin"] if args.profile == "all" else [args.profile]
    for n in names:
        res = generate(n)
        print(f"[{n}] {res['fichiers']} fichiers, {res['taches']} tâches, "
              f"{res['anomalies']} ligne(s) aberrante(s), sha256={res['hash'][:16]}")
        if args.check_hash:
            again = generate(n)["hash"]
            print(f"[{n}] reproductible : {again == res['hash']}")


if __name__ == "__main__":
    main()
