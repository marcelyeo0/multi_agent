"""Ingestion : lecture Excel, choix de l'onglet, détection de la ligne d'en-tête (P3).

Gère : plusieurs onglets, titres au-dessus du tableau, en-tête sur deux lignes
(cellules fusionnées horizontalement), cellules fusionnées verticalement dans les
données, lignes vides et lignes « TOTAL ».
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook


@dataclass
class RawTable:
    """Tableau brut extrait d'un fichier, avant mapping."""
    file: str
    sheet: str
    sheets: list[str]
    header_row: int                 # numéro Excel (1-based) de la 1re ligne d'en-tête
    header_rows: int                # 1 ou 2
    columns: list[str]
    rows: list[list]
    skipped: list[dict] = field(default_factory=list)
    merged_filled: int = 0

    def samples(self, n: int = 3) -> dict[str, list[str]]:
        """Quelques valeurs non vides par colonne (pour le mapper)."""
        out = {}
        for j, c in enumerate(self.columns):
            vals = [r[j] for r in self.rows if j < len(r) and r[j] not in (None, "")]
            out[c] = [v.date().isoformat() if isinstance(v, datetime) else str(v) for v in vals[:n]]
        return out

    def summary(self) -> dict:
        return {"file": self.file, "sheet": self.sheet, "sheets": self.sheets,
                "header_row": self.header_row, "header_rows": self.header_rows,
                "n_columns": len(self.columns), "n_rows": len(self.rows),
                "skipped": self.skipped, "merged_filled": self.merged_filled}


def _grid(ws) -> tuple[list[list], int]:
    """Valeurs de l'onglet, cellules fusionnées remplies avec la valeur du coin haut-gauche."""
    grid = [list(r) for r in ws.iter_rows(values_only=True)]
    filled = 0
    for rng in ws.merged_cells.ranges:
        v = grid[rng.min_row - 1][rng.min_col - 1]
        for r in range(rng.min_row, rng.max_row + 1):
            for c in range(rng.min_col, rng.max_col + 1):
                if (r, c) != (rng.min_row, rng.min_col):
                    grid[r - 1][c - 1] = v
                    filled += 1
    return grid, filled


def _filled(row) -> int:
    return sum(v not in (None, "") for v in row)


def _is_label(v) -> bool:
    """Cellule qui ressemble à un libellé d'en-tête (texte non numérique, non date)."""
    return isinstance(v, str) and bool(v.strip()) and not re.fullmatch(r"[\d\s.,/%:-]+", v.strip())


def _detect_header(grid: list[list]) -> int:
    """Index (0-based) de la ligne d'en-tête : 1re ligne majoritairement textuelle et large."""
    width = max((_filled(r) for r in grid), default=0)
    for i, row in enumerate(grid[:25]):
        labels = sum(_is_label(v) for v in row)
        if labels >= max(4, 0.6 * width) and labels >= 0.8 * _filled(row):
            return i
    raise ValueError("ligne d'en-tête introuvable")


def read_table(path: Path) -> RawTable:
    """Lit un fichier .xlsx et renvoie le tableau de suivi qu'il contient."""
    wb = load_workbook(path, data_only=True)
    # onglet retenu : celui qui a le plus de lignes « larges » (≥ 5 cellules)
    best = max(wb.worksheets, key=lambda ws: sum(_filled(r) >= 5 for r in ws.iter_rows(values_only=True)))
    grid, filled = _grid(best)
    h = _detect_header(grid)
    # en-tête sur deux lignes si une fusion horizontale démarre sur la ligne d'en-tête
    two = any(rg.min_row == h + 1 and rg.max_col > rg.min_col for rg in best.merged_cells.ranges)
    head = grid[h]
    width = max(j for j, v in enumerate(head) if v not in (None, "")) + 1
    cols = []
    for j in range(width):
        parts = [head[j]] + ([grid[h + 1][j]] if two else [])
        parts = [str(p).strip() for p in parts if p not in (None, "")]
        parts = [p for k, p in enumerate(parts) if p not in parts[:k]]  # dédoublonne (fusion verticale)
        cols.append(" ".join(parts) or f"col_{j + 1}")
    rows, skipped = [], []
    for i in range(h + (2 if two else 1), len(grid)):
        row = list(grid[i][:width]) + [None] * max(0, width - len(grid[i]))
        if _filled(row) == 0:
            continue
        first = next(v for v in row if v not in (None, ""))
        if isinstance(first, str) and re.match(r"(?i)^\s*(total|sous-total)", first):
            skipped.append({"ligne_excel": i + 1, "raison": "ligne de total"})
            continue
        if _filled(row) < 3:
            skipped.append({"ligne_excel": i + 1, "raison": "ligne quasi vide"})
            continue
        rows.append(row)
    return RawTable(file=path.name, sheet=best.title, sheets=wb.sheetnames, header_row=h + 1,
                    header_rows=2 if two else 1, columns=cols, rows=rows, skipped=skipped,
                    merged_filled=filled)
