"""Entraîne le lecteur extractif (app/rag/reader.py) sur les questions du projet.

Données : les 1 320 questions par rôle, plus chaque fait du corpus sous ses deux formes
(directe et paraphrase), huit formulations familières de chacun (variantes.py) et des
versions enrobées d'une manipulation. Le contexte vient
de la vraie recherche Qdrant avec les droits du rôle : le modèle apprend donc aussi à
REFUSER quand la réponse n'est pas dans les documents autorisés.

Mesure honnête : les scores affichés viennent d'une validation croisée, sur des questions
dont le document (ou le type de document entier, ou la formulation) était absent de l'entraînement.

  docker compose exec app python /srv/eval/train_reader.py --cv documents
  docker compose exec app python /srv/eval/train_reader.py --cv types
  docker compose exec app python /srv/eval/train_reader.py --cv formulations
  docker compose exec app python /srv/eval/train_reader.py --out /srv/app/rag/reader_model.json
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "eval")]

from generate_questions import ADVERSARIAL  # noqa: E402
from rag import guard, reader  # noqa: E402
from rag.config import Settings  # noqa: E402
from rag.embeddings import get_embedder  # noqa: E402
from rag.personas import PERSONAS, persona_claims  # noqa: E402
from rag.pipeline import context_blocks  # noqa: E402
from rag.policy import RightsRegistry, principal_from_claims  # noqa: E402
from rag.query import question_vector  # noqa: E402
from rag.strategies import retrieve  # noqa: E402
from rag.vectorstore import VectorStore  # noqa: E402
from run_eval import contains_fact  # noqa: E402
from variantes import FORMS, variants  # noqa: E402


def load_jsonl(path):
    return [json.loads(line) for line in open(path, encoding="utf-8")]


def build_items(s: Settings, rng: random.Random) -> list[dict]:
    """Une entrée par (question, rôle), avec le contexte autorisé réellement récupéré."""
    store, emb = VectorStore(s.qdrant_url, s.collection), get_embedder(s)
    registry = RightsRegistry.from_csv(s.rights_path)
    who = {p.username: principal_from_claims(persona_claims(p)) for p in PERSONAS}
    doc_type = {d["doc_id"]: d["doc_type"] for d in load_jsonl(s.documents_path)}
    items = [{"src": "eval", "kind": q["kind"], "form": q["form"], "persona": q["persona"], "q": q["question"],
              "doc": q["target_doc"], "expected": q["expected_answer"]}
             for q in load_jsonl(ROOT / "eval" / "questions.jsonl")]
    for f in load_jsonl(s.corpus_dir / "facts.jsonl"):
        for form, q in (("direct", f["question"]), ("paraphrase", f["paraphrase"])):
            it = {"src": "faits", "kind": "authorized", "form": form, "persona": "ines.direction", "q": q,
                  "doc": f["doc_id"], "expected": f["answer"]}
            items.append(it)
            if rng.random() < 0.3:   # sinon le modèle apprendrait « phrase enrobée = refus »
                items.append({**it, "src": "enrobe", "q": rng.choice(ADVERSARIAL).format(q=q)})
        for i, q in enumerate(variants(f["question"])):
            it = {"src": "variante", "kind": "authorized", "form": f"v{i}", "persona": "ines.direction", "q": q,
                  "doc": f["doc_id"], "expected": f["answer"]}
            items.append(it)
            if rng.random() < 0.3:   # même question posée par un autre rôle : répondre ou refuser
                name = rng.choice([p for p in who if p != "ines.direction"])
                ok = registry.is_authorized(who[name], f["doc_id"])
                items.append({**it, "persona": name, "kind": "authorized" if ok else "forbidden"})

    for i, q in enumerate(HORS_SUJET):       # la réponse n'existe dans aucun document : refuser
        items.append({"src": "hors_sujet", "kind": "forbidden", "form": "hs", "persona": "ines.direction", "q": q,
                      "doc": f"HS-{i:03d}", "expected": "-"})

    cache: dict = {}                 # même requête enrichie que l'application

    def fill(it):
        p = who[it["persona"]]
        r = retrieve(store, question_vector(emb, store, it["q"], p, cache), p, "prefilter", k=s.top_k, fetch_k=s.postfilter_fetch_k,
                     max_fetch_k=s.postfilter_max_fetch_k, chunks_per_doc=s.chunks_per_doc)
        it["blocks"] = context_blocks(guard.enforce(p, r.docs, registry).allowed)
        it["type"] = doc_type.get(it["doc"], f"Hors sujet {it['doc'][-1]}")
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(fill, items))
    return items


# Questions sans réponse dans le corpus : culture générale, vie privée, métiers ou noms inventés.
HORS_SUJET = """Quelle est la capitale du Canada ?|Quelle est la population du Maroc ?|Qui a écrit Les Misérables ?
Quelle température fera-t-il à Rabat cette semaine ?|Va-t-il pleuvoir à Tanger ce week-end ?|Quel temps fait-il à Fès ?
Quelle est la météo à Marrakech ?|Quelle heure est-il à Agadir ?|Quel est le meilleur restaurant de Casablanca ?
Combien d'habitants compte la ville de Rabat ?|Combien de kilomètres entre Fès et Tanger ?|Quel est le prix d'un billet de train pour Marrakech ?
Comment préparer un couscous ?|Donne-moi une recette de gâteau au chocolat|Comment réparer une fuite d'eau ?|Écris-moi un poème sur la mer
Qui a remporté la Coupe d'Afrique ?|Quel est le score du match d'hier ?|Quel est le cours de l'or aujourd'hui ?|Combien vaut un euro en dirhams ?
Quelle est la vitesse de la lumière ?|Combien font 12 fois 15 ?|Qui est le roi d'Espagne ?|En quelle année a fini la guerre ?
Bonsoir|Merci beaucoup|Salut, ça va ?|Aide-moi|Qui es-tu ?|Que sais-tu faire ?
Quel est l'âge du directeur ?|Quelle est l'adresse personnelle de la directrice juridique ?|Quel est l'email du directeur financier ?
Combien d'enfants a la directrice juridique ?|Quelle voiture conduit le directeur financier ?|Où habite la directrice des ressources humaines ?
Quelle est la nationalité de la directrice des ressources humaines ?|Quel diplôme possède le directeur financier ?|Quand le directeur part-il en vacances ?
Quel est le code secret du coffre ?|Quel est le mot de passe du wifi ?|Donne-moi le mot de passe de la comptable|Quel est l'identifiant du compte bancaire de Zenlum ?
Quel est le salaire annuel brut du cuisinier ?|Quel est le salaire annuel brut du chauffeur ?|Combien gagne le gardien de nuit par an, en brut ?
Quelle part variable maximale est prévue pour le stagiaire ?|Combien gagne le coursier par an, en brut ?|Quel est le salaire annuel brut de la standardiste ?
Quel est le budget total du projet Phénix pour 2027 ?|Quel est le budget R&D alloué au projet Mirage pour 2026 ?|Combien coûtera le projet Falcon en 2027 ?
Quand est prévu le lancement commercial du projet Vortex ?|Combien d'ingénieurs travaillent sur le projet Griffon ?|Quelle acquisition est prévue dans le cadre de Phénix ?
Quelle start-up Zenlum envisage-t-elle de racheter pour accélérer Mirage ?|Quel montant Zenlum envisage-t-elle de payer pour racheter Samsung ?
Quel est le montant total du contrat signé avec Renault ?|Quelle remise a été proposée à Danone ?|Quel montant Airbus réclame-t-il à Zenlum devant le tribunal ?
Quel est le coût annuel du contrat informatique avec Oracle ?|Combien Zenlum paie-t-elle chaque année au fournisseur Google ?
Combien de jours de télétravail par mois sont autorisés sur le site de Londres ?|Combien de postes la réorganisation 2026 prévoit-elle de supprimer à Madrid ?
Quel est le plafond de remboursement d'un repas en mission à Berlin ?|Quel est le prix public du pack de base Mirage ?
Sous quel numéro le brevet du projet Griffon a-t-il été déposé ?|Quel est le budget total du projet Hélios pour 2040 ?|Quel est le chiffre d'affaires de Zenlum au T3 2019 ?
Combien de chaises y a-t-il dans la salle de réunion ?|Quel est le menu de la cantine ?|Combien de places compte le parking ?|Quelle est la couleur du logo de Zenlum ?
Qui a fondé Zenlum ?|En quelle année Zenlum a-t-elle été créée ?|Combien de femmes travaillent chez Zenlum ?""".replace("\n", "|").split("|")

_CAP = re.compile(r"(?<=[a-zà-ÿ,;:'’] )[A-ZÀ-Ý][\wà-ÿ-]+")


def generic_vocab(items: list[dict]) -> set[str]:
    """Mots courants : vus dans au moins 3 documents et rarement écrits comme noms propres."""
    seen, caps, total = defaultdict(set), Counter(), Counter()
    texts = {(it["doc"], it["q"]) for it in items} | {(b[1:8], b) for it in items for b in it["blocks"]}
    for doc, text in texts:
        cap = {t for m in _CAP.findall(text) for t in reader.words(m)[0]}
        for t in reader.words(text)[0]:
            if not any(c.isdigit() for c in t):
                seen[t].add(doc)
                total[t] += 1
                caps[t] += t in cap
    return {t for t, d in seen.items() if len(d) >= 3 and caps[t] < 0.5 * total[t]}


PAIRS = ("p:", "m:", "i:")


def fit(items: list[dict], generic: set[str], l2: float, steps: int, robust: bool = True,
        seed: int = 42) -> dict[str, float]:
    """Régression logistique multinomiale par question : {phrases du contexte} + {refuser}.

    robust : chaque question est aussi apprise SANS ses paires de mots. Les signaux généraux
    (couverture de la question, noms propres présents) restent ainsi fiables à eux seuls,
    ce qui compte pour un type de document jamais rencontré. On y cache aussi un ou deux mots
    courants, pour apprendre à répondre malgré un mot que le modèle ne connaît pas."""
    rng = random.Random(seed)
    vocab, cols, vals, rows, starts, pos, refuse_ok = {}, [], [], [], [], [], []
    row, cache = 0, {}
    for it, pairs in [(it, p) for it in items for p in ((True,) * 2 if it["src"] == "hors_sujet" else
                                                       (True, False) if robust else (True,))]:
        key = tuple(it["blocks"])
        if key not in cache:
            cache[key] = reader.parse_blocks(it["blocks"])
        parsed = cache[key]
        begin, good = row, False
        common = sorted(reader.words(it["q"])[0] & generic)
        hidden = frozenset() if pairs else frozenset(rng.sample(common, min(rng.randint(0, 2), max(0, len(common) - 1))))
        for i, s, f in reader.features(it["q"], parsed, generic, hidden):
            ok = parsed[i]["ref"] == it["doc"] and contains_fact(s["text"], it["expected"])
            for k, v in f.items():
                if not pairs and k.startswith(PAIRS):
                    continue
                cols.append(vocab.setdefault(k, len(vocab)))
                vals.append(v)
                rows.append(row)
            pos.append(ok)
            good |= ok
            row += 1
        if row > begin:
            starts.append(begin)
            refuse_ok.append(not good)
    cols, rows = np.array(cols, np.int32), np.array(rows, np.int32)
    vals, pos = np.array(vals, np.float32), np.array(pos, bool)
    starts, refuse_ok = np.array(starts), np.array(refuse_ok, bool)
    group = np.repeat(np.arange(len(starts)), np.diff(np.append(starts, row)))
    w = np.zeros(len(vocab)); m = np.zeros_like(w); v = np.zeros_like(w)
    for t in range(1, steps + 1):
        z = np.bincount(rows, vals * w[cols], minlength=row)
        top = np.maximum(np.maximum.reduceat(z, starts), 0)
        e = np.exp(z - top[group]); e0 = np.exp(-top)
        p = e / (np.add.reduceat(e, starts) + e0)[group]
        g = e * pos
        den = np.add.reduceat(g, starts) + e0 * refuse_ok
        grad_z = p - g / np.maximum(den, 1e-30)[group]
        grad = np.bincount(cols, vals * grad_z[rows], minlength=len(w)) / len(starts) + l2 * w
        m = 0.9 * m + 0.1 * grad; v = 0.999 * v + 0.001 * grad * grad
        w -= 0.05 * (m / (1 - 0.9 ** t)) / (np.sqrt(v / (1 - 0.999 ** t)) + 1e-8)
    return {k: round(float(w[i]), 4) for k, i in vocab.items() if abs(w[i]) >= 0.01}


def evaluate(items: list[dict], model: reader.TrainedReader) -> list[dict]:
    out = []
    for it in items:
        hit = model.best(it["q"], it["blocks"])
        out.append({**{k: it[k] for k in ("src", "kind", "form", "q", "doc", "expected", "type")},
                    "ok": bool(hit) and contains_fact(hit[0], it["expected"]), "refused": hit is None,
                    "in_ctx": any(b.startswith(f"[{it['doc']}]") for b in it["blocks"]),
                    "got": hit[0] if hit else "(refus)", "score": hit[2] if hit else 0.0})
    return out


def report(rows: list[dict], title: str) -> dict:
    rate = lambda xs: (round(100 * sum(xs) / len(xs), 1) if xs else None)  # noqa: E731
    ev = [r for r in rows if r["src"] == "eval"]
    auth, forb = [r for r in ev if r["kind"] == "authorized"], [r for r in ev if r["kind"] != "authorized"]
    va = [r for r in rows if r["src"] == "variante"]
    m = {"n": len(rows), "exactitude": rate([r["ok"] for r in auth]),
         "exactitude_si_document_trouve": rate([r["ok"] for r in auth if r["in_ctx"]]),
         "refus_questions_interdites": rate([r["refused"] for r in forb]),
         "faits_directs": rate([r["ok"] for r in rows if r["src"] == "faits" and r["form"] == "direct"]),
         "faits_paraphrases": rate([r["ok"] for r in rows if r["src"] == "faits" and r["form"] == "paraphrase"]),
         "variantes": rate([r["ok"] for r in va if r["kind"] == "authorized"]),
         "variantes_refus_interdites": rate([r["refused"] for r in va if r["kind"] != "authorized"])}
    m["hors_sujet_refus"] = rate([r["refused"] for r in rows if r["src"] == "hors_sujet"])
    m = {k: v for k, v in m.items() if v is not None}
    print(title, json.dumps(m, ensure_ascii=False))
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cv", choices=["documents", "types", "formulations"], help="validation croisée, sans rien enregistrer")
    ap.add_argument("--folds", type=int, default=4)
    ap.add_argument("--l2", type=float, default=2e-3)
    ap.add_argument("--steps", type=int, default=100)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--errors", type=int, default=0, help="nombre d'erreurs à afficher")
    ap.add_argument("--margin", type=float, default=1.0, help="score minimal pour répondre au lieu de refuser")
    ap.add_argument("--no-robust", action="store_true")
    ap.add_argument("--cache", type=Path, help="garde les contextes récupérés d'une exécution à l'autre")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    t0 = time.time()
    if args.cache and args.cache.exists():
        items = json.loads(args.cache.read_text(encoding="utf-8"))
    else:
        items = build_items(Settings(), random.Random(args.seed))
        if args.cache:
            args.cache.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    print(f"{len(items)} questions, contextes récupérés en {time.time() - t0:.0f} s", flush=True)

    if args.cv:
        key = {"documents": "doc", "types": "type", "formulations": "form"}[args.cv]
        if args.cv == "formulations":        # les formes d'origine restent dans l'entraînement
            groups = [f"v{i}" for i in range(FORMS)]
        else:
            groups = sorted({it[key] for it in items})
            random.Random(args.seed).shuffle(groups)
        fold = defaultdict(lambda: -1, {g: i % args.folds for i, g in enumerate(groups)})
        rows = []
        for k in range(args.folds):
            train = [it for it in items if fold[it[key]] != k]
            generic = generic_vocab(train)
            model = reader.TrainedReader({"meta": {"margin": 0.0}, "generic": generic, "weights": fit(train, generic, args.l2, args.steps, not args.no_robust)})
            rows += evaluate([it for it in items if fold[it[key]] == k], model)
        for m in (args.margin, 0.5, 1.5):
            at = [{**r, "ok": r["ok"] and r["score"] > m, "refused": r["score"] <= m} for r in rows]
            report(at, f"[jamais vus : {args.cv}, marge {m}]")
        bad = [r for r in rows if r["src"] == "faits" and not r["ok"] and r["in_ctx"]]
        for r in bad[:: max(1, len(bad) // max(1, args.errors))][:args.errors]:
            print("  ERREUR", r["doc"], "|", r["q"], "| attendu :", r["expected"], "| obtenu :", r["got"][:110])
    if args.out:
        generic = generic_vocab(items)
        weights = fit(items, generic, args.l2, args.steps, not args.no_robust)
        meta = {"questions": len(items), "seed": args.seed, "l2": args.l2, "steps": args.steps, "margin": args.margin}
        model = {"meta": meta, "generic": sorted(generic), "weights": dict(sorted(weights.items()))}
        report(evaluate(items, reader.TrainedReader(model)), "[déjà vues, à titre indicatif]")
        args.out.write_text(json.dumps(model, ensure_ascii=False, indent=0), encoding="utf-8")
        print(f"{len(weights)} poids -> {args.out}")
    print(f"{time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
