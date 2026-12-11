"""Restitution : synthèses Markdown -> fichiers .md et une page HTML autonome (P7)."""
from __future__ import annotations

import html
import json
import re
from pathlib import Path


def _inline(s: str) -> str:
    s = html.escape(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\*(.+?)\*", r"<em>\1</em>", s)
    return s


def md_to_html(md: str) -> str:
    """Convertisseur Markdown minimal : titres, listes, tableaux, gras, italique."""
    out, lines, i = [], md.splitlines(), 0
    while i < len(lines):
        ln = lines[i].rstrip()
        if ln.startswith("|"):
            block = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            head, body = block[0], [r for r in block[1:] if not all(re.fullmatch(r":?-+:?", c) for c in r)]
            out.append("<table><thead><tr>" + "".join(f"<th>{_inline(c)}</th>" for c in head) +
                       "</tr></thead><tbody>" + "".join(
                           "<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in r) + "</tr>" for r in body) +
                       "</tbody></table>")
            continue
        if m := re.match(r"(#{1,6})\s+(.*)", ln):
            n = min(len(m[1]) + 1, 6)
            out.append(f"<h{n}>{_inline(m[2])}</h{n}>")
        elif ln.startswith("- "):
            items = []
            while i < len(lines) and lines[i].startswith("- "):
                items.append(f"<li>{_inline(lines[i][2:])}</li>")
                i += 1
            out.append("<ul>" + "".join(items) + "</ul>")
            continue
        elif ln:
            out.append(f"<p>{_inline(ln)}</p>")
        i += 1
    return "\n".join(out)


CSS = """
:root{--bg:#0f1420;--card:#171e2e;--ink:#e8ecf4;--mute:#93a0b8;--ok:#3ecf8e;--warn:#f5a524;--bad:#f0565b;--acc:#6aa8ff}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,Segoe UI,sans-serif}
header{padding:18px 28px;border-bottom:1px solid #263049;display:flex;gap:16px;align-items:baseline;flex-wrap:wrap}
header h1{margin:0;font-size:22px}header span{color:var(--mute)}
nav{display:flex;gap:8px;padding:12px 28px}nav button{background:#202a3f;border:1px solid #2c3854;color:var(--ink);
padding:8px 14px;border-radius:8px;font-size:15px;cursor:pointer}nav button.on{background:var(--acc);color:#071226;border-color:var(--acc)}
main{padding:0 28px 28px}section{display:none;background:var(--card);border-radius:14px;padding:18px 24px;max-width:1200px}
section.on{display:block}table{border-collapse:collapse;width:100%;margin:10px 0}th,td{padding:7px 10px;border-bottom:1px solid #263049;text-align:right}
th:first-child,td:first-child{text-align:left}#direction table td{font-size:34px;text-align:center}#direction th{text-align:center;color:var(--mute)}
h4{font-size:20px;margin:6px 0}h5{font-size:17px;margin:16px 0 4px;color:var(--acc)}li{margin:4px 0}
.foot{color:var(--mute);font-size:13px;margin-top:14px}
"""


def write_outputs(run_dir: Path, reports: dict, meta: dict) -> dict:
    """Écrit synthese_<niveau>.md et synthese.html ; renvoie les chemins."""
    paths = {}
    for sec in ("direction", "projet", "lots"):
        p = run_dir / f"synthese_{sec}.md"
        p.write_text(reports.get(sec, "") + "\n", encoding="utf-8")
        paths[sec] = p.name
    tabs = [("direction", "Direction"), ("projet", "Chef de projet"), ("lots", "Chefs de lot")]
    body = "".join(f'<section id="{s}" class="{"on" if s == "direction" else ""}">{md_to_html(reports.get(s, ""))}'
                   f'</section>' for s, _ in tabs)
    nav = "".join(f'<button data-s="{s}" class="{"on" if s == "direction" else ""}">{t}</button>' for s, t in tabs)
    foot = (f"Run {meta['run_id']} · profil {meta['profile']} · mode {meta['mode']} · "
            f"{meta['judge_rejects']} rejet(s) du juge · chiffres vérifiés : {meta['checked']}")
    page = f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Synthèse — {html.escape(meta['projet'])}</title>
<style>{CSS}</style></head><body>
<header><h1>{html.escape(meta['projet'])}</h1><span>Synthèse au {meta['date_statut']} — validée par l'agent juge</span></header>
<nav>{nav}</nav><main>{body}<p class="foot">{html.escape(foot)}</p></main>
<script>document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>{{
document.querySelectorAll('nav button,section').forEach(e=>e.classList.remove('on'));
b.classList.add('on');document.getElementById(b.dataset.s).classList.add('on');}});</script>
</body></html>"""
    (run_dir / "synthese.html").write_text(page, encoding="utf-8")
    paths["html"] = "synthese.html"
    return paths


def dump_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
