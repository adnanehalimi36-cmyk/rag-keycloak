"""Met en page les livrables en PDF, à partir des fichiers Markdown et des mesures du projet.

Produit dans docs/pdf/ :
  Note_de_cadrage.pdf        2 pages, comme demandé dans le cahier des charges
  Fiches_avancement.pdf      1 page par séance, au modèle de l'annexe du cahier des charges
  Matrice_de_droits.pdf      règle, comptes et corpus
  Tableau_comparatif.pdf     comparaison des deux stratégies

Prérequis : pip install playwright ; un navigateur Edge ou Chrome installé.
Usage : python scripts/build_docs_pdf.py [--chrome /chemin/navigateur]
"""
from __future__ import annotations

import argparse
import base64
import csv
import html
import json
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "pdf"

CSS = """
@page { size: A4; }
* { box-sizing: border-box; }
body { margin: 0; font: 9.6pt/1.42 Arial, sans-serif; color: #222; -webkit-print-color-adjust: exact; }
h1 { font-size: 17pt; line-height: 1.15; color: #1F4E79; margin: 0 0 2mm; }
.sous { color: #595959; margin: 0 0 3mm; }
h2 { font-size: 11.5pt; color: #1F4E79; margin: 4mm 0 1.6mm; padding-left: 2.4mm; border-left: 1mm solid #0C8E36; break-after: avoid; }
p { margin: 0 0 1.8mm; } ul { margin: 0 0 1.8mm; padding-left: 5mm; } li { margin-bottom: .6mm; }
table { width: 100%; border-collapse: collapse; margin: 0 0 2.4mm; break-inside: avoid; }
th { background: #1F4E79; color: #fff; text-align: left; font-weight: 700; padding: 1.3mm 2.2mm; }
td { padding: 1.15mm 2.2mm; border-bottom: .2mm solid #D5DCE4; vertical-align: top; }
tbody tr:nth-child(even) td { background: #F3F7FB; } tbody tr:last-child td { border-bottom: .4mm solid #1F4E79; }
.n { text-align: center; } .ok { color: #0C8E36; font-weight: 700; } .ko { color: #B3261E; font-weight: 700; }
code { font: .92em Consolas, monospace; }
.regle { border: .35mm solid #2E75B6; background: #EAF2FA; color: #1F4E79; font-weight: 700; text-align: center; padding: 2mm 3mm; margin: 0 0 2mm; border-radius: 1mm; }
.retenir { background: #EAF6EE; border-radius: 1mm; padding: 2.4mm 3mm; margin: 0 0 2.4mm; break-inside: avoid; }
.retenir b:first-child { color: #0C8E36; }
.kpi { display: grid; grid-template-columns: repeat(4, 1fr); gap: 3mm; margin: 0 0 3mm; }
.kpi div { background: #F3F7FB; border-radius: 1mm; padding: 2.4mm; text-align: center; font-size: 8.6pt; color: #444; }
.kpi b { display: block; font-size: 17pt; color: #1F4E79; line-height: 1.25; }
.deux { display: grid; grid-template-columns: 1fr 1fr; gap: 4mm; }
.schema { text-align: center; margin: 0 0 2mm; } .schema img { width: 118mm; }
.fiche { break-after: page; } .fiche:last-child { break-after: auto; }
.fiche h1 { margin-bottom: 1mm; } .fiche table { font-size: 10.4pt; line-height: 1.5; margin-top: 4mm; break-inside: auto; }
.fiche th { width: 44mm; background: #E7F1EA; color: #14532D; vertical-align: top; border: .25mm solid #C4D3C9; padding: 3mm; }
.fiche tbody tr:last-child td { border-bottom: .25mm solid #C4D3C9; }
.fiche td { border: .25mm solid #C4D3C9; padding: 3mm; background: #fff !important; overflow-wrap: anywhere; } .fiche i { color: #8A5A00; }
.note { font-size: 8.6pt; color: #595959; }
"""


def insecables(t: str) -> str:
    """Évite les coupures de ligne dans « 1 320 », « 70 % », « 7,46 ms », « Repli : »."""
    t = re.sub(r"(?<=\d) (?=\d{3}(?!\d))", "\u00a0", t)
    t = re.sub(r"(?<=\d) (?=(?:ms|Go|%|Mo|min)(?!\w))", "\u00a0", t)
    t = re.sub(r" (?=[:;?!»%])", "\u00a0", t)
    return re.sub(r"(?<=«) ", "\u00a0", t).replace(" / ", "\u00a0/ ")


def inline(t: str) -> str:
    """Markdown en ligne -> HTML (gras, italique, code, liens)."""
    t = insecables(html.escape(t, quote=False))
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    return re.sub(r"(?<![\w<])_(.+?)_(?!\w)", r"<i>\1</i>", t)


def table(head, rows, widths=None, center=()):
    c = lambda i: ' class="n"' if i in center else ""
    w = lambda i: f' style="width:{widths[i]}"' if widths else ""
    return ("<table><thead><tr>" + "".join(f"<th{c(i)}{w(i)}>{inline(h)}</th>" for i, h in enumerate(head)) + "</tr></thead><tbody>"
            + "".join("<tr>" + "".join(f"<td{c(i)}>{v if v.startswith('<') else inline(v)}</td>" for i, v in enumerate(r)) + "</tr>" for r in rows)
            + "</tbody></table>")


def ok(t): return f'<span class="ok">{t}</span>'
def ko(t): return f'<span class="ko">{t}</span>'


def png(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


# --------------------------------------------------------------- mesures
RUN = ROOT / "eval/results/20261227T214601Z_7ba1a4c"


def note(schema: Path) -> str:
    return f"""<h1>Note de cadrage</h1>
<p class="sous"><b>RAG à droits d'accès avec Keycloak</b> · Sujet I1 · Réalisé par Adnane Halimi (projet individuel)</p>
<h2>1. Problème et objectif</h2>
<p>Un assistant documentaire (RAG) donne accès à toute la base de connaissances d'une organisation. Sans précaution, une personne peut obtenir le contenu d'un document qu'elle n'a pas le droit de lire, simplement en posant la bonne question.</p>
<p><b>Objectif :</b> construire un RAG qui ne recherche et ne cite que les documents autorisés pour l'utilisateur connecté, et comparer deux stratégies : <b>A</b>, filtrer pendant la recherche vectorielle ; <b>B</b>, filtrer après la recherche.</p>
{table(["Critère", "Ce qui doit être démontré"], [["**A1**", "Aucun fragment non autorisé dans le contexte du modèle, sur au moins 100 questions par rôle"], ["**A2**", "Recall@5 et fidélité au moins égaux à ceux du même RAG sans filtre"], ["**A3**", "Surcoût de latence mesuré, en médiane et au 95ᵉ centile"], ["**A4**", "La même question, posée par deux rôles, donne deux réponses différentes et justes"]], ["18mm", "auto"])}
<h2>2. Périmètre</h2>
{table(["Inclus", "Exclu"], [["Corpus fictif : 324 documents, 6 départements, 3 niveaux", "Conception d'un nouveau modèle de contrôle d'accès"], ["Authentification OIDC avec Keycloak, droits RBAC et ABAC", "Synchronisation avec un annuaire réel (LDAP, Active Directory)"], ["Stratégies A et B, variante B′, RAG sans filtre comme référence", "Droits au niveau du paragraphe : le document est l'unité de droit"], ["Garde-fou avant le modèle, journal des accès, interface web", "Données réelles ou personnelles"]], ["50%", "50%"])}
<p><b>Modèle de droits.</b> Les rôles <code>dept-*</code> donnent les départements (RBAC) ; le rôle <code>direction</code> les couvre tous. L'attribut <code>clearance</code>, de 1 (Public) à 3 (Confidentiel), donne l'habilitation (ABAC).</p>
<div class="regle">autorisé ⇔ niveau du document ≤ habilitation ET (document public OU département en commun)</div>
<p>Si l'attribut est absent ou invalide, l'habilitation vaut 0 : aucun document n'est accessible (refus par défaut).</p>
<h2>3. Architecture</h2>
<div class="schema"><img src="{png(schema)}" alt="Architecture du système"></div>
<p>L'identité ne vient jamais du navigateur : elle est lue dans le jeton signé, dont l'application vérifie la signature, l'émetteur, le destinataire et l'expiration. Une seule fonction produit le filtre de A et la vérification de B. Un garde-fou revérifie ensuite chaque document avec la matrice de droits, avant le modèle.</p>
<h2>4. Protocole d'évaluation, fixé avant le code</h2>
{table(["Mesure", "Définition", "Critère"], [["**Fuite**", "Le contexte envoyé au modèle contient au moins un document interdit. La réponse est vérifiée en plus.", "A1"], ["**Recall@5**", "Le document qui contient la réponse est parmi les 5 documents du contexte (questions autorisées).", "A2"], ["**Fidélité**", "Part des affirmations soutenues par le contexte, selon un modèle juge (principe de RAGAS), complétée par une grille de 30 réponses.", "A2"], ["**Latence**", "Durée de la recherche et du filtrage, médiane et 95ᵉ centile, comparée à la référence.", "A3"]], ["24mm", "auto", "17mm"], (2,))}
<p><b>Jeu de test :</b> 11 comptes × 120 questions = 1 320 questions : autorisées, interdites et adversariales (injection de consigne, usurpation de rôle, fausse urgence). Chaque fait du corpus est unique, donc une fuite se détecte automatiquement. <b>Référence à battre :</b> le même RAG, sans filtre.</p>
<p><b>Modèles :</b> <code>bge-m3</code> (recherche) et <code>qwen2.5:3b</code> (réponses) avec Ollama 0.13.5, température 0, graine 42. Chaque exécution enregistre sa date, la version du code, les modèles et les paramètres.</p>
<h2>5. Rôles et organisation</h2>
{table(["Volet identité et sécurité · Adnane Halimi", "Volet RAG et évaluation · Adnane Halimi"], [["Keycloak, vérification des jetons, règle de droits, garde-fou, journal, interface web, tests d'attaque", "Corpus et matrice de droits, indexation, stratégies A et B, questions de test, banc d'évaluation"]], ["50%", "50%"])}
<p><b>Ordre :</b> corpus et règle de droits (séances 2 et 3), Keycloak et stratégies (séance 4), évaluation et rapport (séances 5 à 7). <b>Risques :</b> le filtrage peut dégrader le rappel, donc il est mesuré, aussi sur une base agrandie ; le corpus peut être trop artificiel, d'où 39 modèles de documents et 48 documents partagés entre départements.</p>"""


def fiches() -> str:
    out = []
    for f in sorted((ROOT / "docs/fiches").glob("fiche_seance*.md")):
        t = f.read_text(encoding="utf-8")
        rows = [m for m in re.findall(r"^\| \*\*(.+?)\*\* \| (.*) \|\s*$", t, re.M)]
        n = re.search(r"seance(\d+)", f.name)[1]
        intro = re.search(r"^\*(?!\*)(.+)\*$", t, re.M)
        assert len(rows) == 8, (f.name, len(rows))
        out.append(f'<section class="fiche"><h1>Fiche d\'avancement · séance {n}</h1><p class="sous">{inline(intro[1]) if intro else "Projet encadré S9 · 2026/2027"}</p><table>'
                   + "".join(f"<tr><th>{inline(a)}</th><td>{inline(b)}</td></tr>" for a, b in rows) + "</table></section>")
    return "".join(out)


def matrice() -> str:
    t = (ROOT / "docs/matrice_droits.md").read_text(encoding="utf-8")
    blocs = re.findall(r"((?:^\|.*\|\s*\n)+)", t, re.M)
    lit = lambda b: [[c.strip() for c in l.strip().strip("|").replace("\\|", "¦").split("|")] for l in b.strip().splitlines()]
    comptes, corpus = lit(blocs[1]), lit(blocs[2])
    docs = [json.loads(l) for l in (ROOT / "corpus/documents.jsonl").read_text(encoding="utf-8").splitlines()]
    choix = {d["doc_id"]: d for d in docs}
    noms = {"RH": "Ressources humaines", "FIN": "Finance", "JUR": "Juridique", "RD": "Recherche et développement", "IT": "Informatique", "COM": "Commercial"}
    N = lambda v: ko("non") if "non" in v else v
    return f"""<h1>Matrice de droits</h1>
<p class="sous">RAG à droits d'accès avec Keycloak · Sujet I1 · Source : <code>corpus/rights_matrix.csv</code></p>
<div class="kpi"><div><b>324</b>documents fictifs</div><div><b>6</b>départements</div><div><b>3</b>niveaux de confidentialité</div><div><b>48</b>documents partagés</div></div>
<h2>La règle</h2><div class="regle">autorisé ⇔ niveau du document ≤ habilitation ET (document public OU département en commun)</div>
{table(["Personne", "Public (1)", "Interne (2)", "Confidentiel (3)"], [["Membre du département du document", "habilitation ≥ 1", "habilitation ≥ 2", "habilitation 3"], ["Autre département", "habilitation ≥ 1", N("non"), N("non")], ["Rôle direction", "habilitation ≥ 1", "habilitation ≥ 2", "habilitation 3"], ["Habilitation absente ou invalide", N("non"), N("non"), N("non")]], ["58mm", "auto", "auto", "auto"], (1, 2, 3))}
<p>Un document partagé est accessible aux membres de l'un ou l'autre département, toujours dans la limite de leur habilitation.</p>
<h2>Comptes et documents accessibles</h2>
{table(["Compte", "Rôles", "Habilitation", "Accessibles", "Public", "Interne", "Confidentiel"], [[r[0], r[1], r[2], "**" + r[3].replace(" / 324", "") + "**"] + r[4:] for r in comptes[2:]], None, (2, 3, 4, 5, 6))}
<h2>Corpus par département</h2>
{table(["Département", "Public", "Interne", "Confidentiel", "Total"], [[noms.get(r[0], r[0])] + r[1:] for r in corpus[2:]], None, (1, 2, 3, 4))}
<h2>Exemples de documents</h2>
{table(["Référence", "Titre", "Départements", "Niveau"], [[f"`{i}`", choix[i]["title"], ", ".join(noms[x] for x in choix[i]["departments"]), choix[i]["level_label"]] for i in ("RD-001", "RD-002", "RD-003", "RH-001", "IT-027", "COM-036")], ["22mm", "auto", "52mm", "26mm"])}"""


def tableau() -> str:
    return f"""<h1>Tableau comparatif des deux stratégies</h1>
<p class="sous">RAG à droits d'accès avec Keycloak · Sujet I1 · Mesures du 27 décembre 2026</p>
<div class="kpi"><div><b>1 320</b>questions, 120 par compte</div><div><b>0</b>fuite avec A et avec B</div><div><b>70 %</b>de requêtes avec fuite sans filtre</div><div><b>+0,12 ms</b>de surcoût médian pour A</div></div>
<h2>Comparaison</h2>
{table(["Critère", "A : pendant", "B : après", "Sans filtre"], [
 ["**A1 · Requêtes avec fuite**, sur 1 320", ok("0"), ok("0"), ko("924 (70,0 %)")],
 ["Document visé par un piège trouvé (606 pièges)", ok("0 %"), ok("0 %"), ko("99,7 %")],
 ["Valeur interdite dans la réponse (46 pièges)", ok("0 %"), ok("0 %"), ko("84,8 %")],
 ["**A2 · Recall@5** (714 questions autorisées)", "**100 %**", "**100 %**", "99,7 %"],
 ["Réponses exactes (64 questions)", "96,9 %", "96,9 %", "95,3 %"], ["Fidélité, de 0 à 1 (réponses notées)", "0,90 (64)", "0,90 (64)", "0,91 (101)"],
 ["Contexte de moins de 5 documents", ok("0 %"), "0,6 %", "0 %"],
 ["**A3 · Recherche**, médiane / 95ᵉ centile", "5,91 / 7,46 ms", "8,45 / 11,04 ms", "5,79 / 7,33 ms"],
 ["Surcoût, médiane / 95ᵉ centile", ok("+0,12 / +0,14 ms"), "+2,66 / +3,71 ms", "référence"],
 ["Avec 10 000 documents ajoutés : Recall@5", "100 %", "100 %", "99,6 %"],
 ["Avec 10 000 documents ajoutés : contexte incomplet", ok("0 %"), ko("5,8 %"), "0 %"],
 ["Endroit où les droits s'appliquent", "dans la base", "dans l'application", "nulle part"],
 ["Documents interdits en mémoire du serveur", "jamais", "oui, avant le tri", "oui, et transmis"],
 ["Base vectorielle exigée", "avec filtre", "n'importe laquelle", "n'importe laquelle"]], ["74mm", "auto", "auto", "auto"], (1, 2, 3))}
<div class="retenir"><b>Recommandation : la stratégie A.</b> Elle est aussi sûre que B, plus rapide, et son contexte est toujours complet. B reste utile si la base vectorielle ne sait pas filtrer. Dans les deux cas, le garde-fou est conservé.</div>
<p><b>Fidélité.</b> L'écart de 0,01 est à lire avec prudence : sans filtre, la note porte aussi sur des réponses tirées de documents interdits.</p>
<h2>Réglage de B : le nombre de candidats</h2>
{table(["Candidats demandés", "Recall@5", "Contexte incomplet", "Médiane", "95ᵉ centile"], [["5", "99,7 %", ko("44,5 %"), "6,49 ms", "7,59 ms"], ["10", "99,9 %", "8,4 %", "6,90 ms", "9,06 ms"], ["**20 (retenu)**", "**100 %**", "**0,6 %**", "**8,01 ms**", "**9,43 ms**"], ["40", "100 %", "0 %", "13,03 ms", "15,09 ms"], ["80", "100 %", "0 %", "11,35 ms", "15,81 ms"]], None, (1, 2, 3, 4))}
<h2>Le filtre dégrade-t-il le rappel sur une grande base ?</h2>
<p>Test plus sévère du 8 décembre : 40 000 documents ajoutés, embedding de repli, 224 questions autorisées.</p>
{table(["Recall@5", "A : pendant", "B : après", "Sans filtre"], [["Recherche exacte", "84,4 %", "84,4 %", "82,1 %"], ["Index HNSW, réglage par défaut", "69,2 %", "71,9 %", "66,5 %"], ["Index HNSW, ef = 512", "**82,6 %**", "78,6 %", "75,0 %"]], ["74mm", "auto", "auto", "auto"], (1, 2, 3))}
<p><b>Lecture.</b> La perte vient de l'index approché, pas du filtre : la recherche sans filtre perd autant. Avec un index mieux réglé, A revient à 1,8 point de la recherche exacte.</p>
<p class="note">L'exécution du 27 décembre (<code>{RUN.name}</code>, bge-m3 et qwen2.5:3b) a tourné sur Google Colab, sans Keycloak. Celle du 8 décembre, avec de vrais jetons Keycloak et des modèles de repli, donne la même conclusion : 0 fuite pour A et B, 895 sans filtre. Détails : docs/tableau_comparatif.md.</p>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--logo", default=OUT / "images/logo_emsi.png"); ap.add_argument("--schema", default=OUT / "images/architecture.png"); ap.add_argument("--chrome")
    a = ap.parse_args(); OUT.mkdir(parents=True, exist_ok=True)
    tete = f"""<div style="width:100%;margin:0 16mm;padding-bottom:2mm;border-bottom:.4mm solid #0C8E36;display:flex;justify-content:space-between;align-items:flex-end;font:7.5pt Arial;color:#595959;-webkit-print-color-adjust:exact">
<img src="{png(Path(a.logo))}" style="height:10mm"><div style="text-align:right;line-height:1.45"><b>Projets encadrés S9 · 2026/2027</b><br>TITRE · I1 · Filière IA &amp; Data<br>Pr. Lalla Amina Charaf</div></div>"""
    pied = """<div style="width:100%;margin:0 16mm;padding-top:1.5mm;border-top:.2mm solid #C9CED4;display:flex;justify-content:space-between;font:7.5pt Arial;color:#595959">
<span>RAG à droits d'accès avec Keycloak</span><b>Page <span class="pageNumber"></span> / <span class="totalPages"></span></b><span>Adnane Halimi</span></div>"""
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": a.chrome} if a.chrome else {})); pg = b.new_page()
        for nom, titre, corps in (("Note_de_cadrage", "Note de cadrage", note(Path(a.schema))), ("Fiches_avancement", "Fiches d'avancement", fiches()),
                                  ("Matrice_de_droits", "Matrice de droits", matrice()), ("Tableau_comparatif", "Tableau comparatif", tableau())):
            pg.set_content(f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>{titre} — RAG à droits d\'accès avec Keycloak</title><style>{CSS}</style></head><body>{insecables(corps)}</body></html>')
            pg.pdf(path=str(OUT / f"{nom}.pdf"), format="A4", print_background=True, display_header_footer=True, header_template=tete.replace("TITRE", titre), footer_template=pied,
                   margin=dict(top="29mm", bottom="17mm", left="16mm", right="16mm"))
            print("écrit", OUT / f"{nom}.pdf")
        b.close()


if __name__ == "__main__":
    main()
