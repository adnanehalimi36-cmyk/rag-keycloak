"""Lecteur extractif ENTRAÎNÉ : choisit la phrase du contexte qui répond à la question.

Il remplace le simple recouvrement de mots du mode léger. Un petit modèle linéaire
(poids dans reader_model.json) note chaque phrase ; si aucune ne dépasse le score de
l'option « refuser » (fixé à 0), l'assistant refuse. Il ne fait que CITER une phrase du
contexte autorisé : il ne rédige rien et n'élargit jamais les droits.

Entraînement et mesure hors échantillon : eval/train_reader.py.
Les paires de mots apprises n'utilisent que le vocabulaire courant : les noms propres
(projets, clients, villes) et les nombres en sont exclus, donc le modèle s'applique à
des documents qu'il n'a jamais vus et ne mémorise aucune réponse.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .embeddings import FRENCH_STOPWORDS, _normalize
from .synonyms import synonyms

MODEL_PATH = Path(__file__).with_name("reader_model.json")
CAUTION = 1.0             # marge ajoutée quand un mot de la question est inconnu (« … du jardinier »)

_SENT = re.compile(r"(?<=[.!?])\s+|\n+")
_REF = re.compile(r"^\[([A-Z]+-\d{3})\]")
_WORD = re.compile(r"[a-z0-9]+")
_WH = {"combien": "combien", "quand": "quand", "quel": "quel", "quelle": "quel", "quels": "quel",
       "quelles": "quel", "qui": "qui", "comment": "comment"}
_STOP = {_normalize(w) for w in FRENCH_STOPWORDS}
_COMPANY = "zenlu"        # racine du nom de l'entreprise : présente ou non, elle ne distingue aucun document
_MONTHS = "janvier|fevrier|mars|avril|mai|juin|juillet|aout|septembre|octobre|novembre|decembre"
_SHAPES = [
    ("dh", re.compile(r"\d\s*(dh|mad|dirhams)\b")),
    ("pct", re.compile(r"\d\s*%|pour cent")),
    ("date", re.compile(rf"\b\d{{1,2}}(er)?\s+({_MONTHS})\b|\b({_MONTHS})\s+\d{{4}}\b|trimestre|\bt[1-4]\s+\d{{4}}")),
    ("duree", re.compile(r"\d\s*(heures?|minutes?|jours?|semaines?|mois|ans?|annees?)\b")),
    ("code", re.compile(r"\b[a-z]{2,}-\d{2,}")),
]


def stem(w: str) -> str:
    """Racine approximative : « recrutement » et « recruter » deviennent « recru »."""
    return w if w.isdigit() else w[:5]


def words(text: str) -> tuple[set[str], set[str]]:
    """(racines de mots pleins, mots interrogatifs)"""
    toks = _WORD.findall(_normalize(text))
    return ({stem(t) for t in toks if t not in _STOP and (len(t) > 1 or t.isdigit())},
            {_WH[t] for t in toks if t in _WH})


def proper_names(question: str) -> set[str]:
    """Racines des noms propres (majuscule hors début de phrase) et des nombres."""
    toks = re.findall(r"[^\W_]+", question)
    return {stem(_normalize(t)) for i, t in enumerate(toks) if t.isdigit() or (i and t[0].isupper())}


def shapes(sentence: str) -> list[str]:
    s = _normalize(sentence)
    found = [name for name, rx in _SHAPES if rx.search(s)]
    if not found:
        found = ["nombre"] if re.search(r"\d", s) else ["texte"]
    return found


def parse_blocks(blocks: list[str]) -> list[dict]:
    """Découpe chaque bloc « [ID] titre (niveau)\\n texte » en phrases candidates."""
    out = []
    for block in blocks:
        m = _REF.match(block)
        header = block.split("\n", 1)[0]
        sents = []
        for raw in _SENT.split(block):
            s = raw.strip()
            if not s or s.startswith(("[", "Référence :", "Classification :")) or s in header:
                continue                               # on ne répond pas avec un titre
            sents.append({"text": s, "stems": words(s)[0], "shapes": shapes(s)})
        out.append({"ref": m.group(1) if m else "?", "title": words(header)[0],
                    "stems": words(block)[0], "sents": sents})
    return out


def features(question: str, parsed: list[dict], generic: set[str], hidden: frozenset[str] = frozenset()):
    """Produit (indice du bloc, phrase, {caractéristique: valeur}) pour chaque phrase candidate.

    Trois sortes de mots dans la question : courants (vus à l'entraînement), noms propres et
    nombres (doivent figurer dans le document), inconnus (« perçoit », « exactement ») qui ne
    prouvent rien et sont seulement comptés. `hidden` simule des mots inconnus à l'entraînement."""
    q, wh = words(question)
    if len(q) > 1:
        q.discard(_COMPANY)
    q_gen = {t for t in q if t in generic and t not in hidden}
    names, context = proper_names(question), set().union(*(b["stems"] for b in parsed))
    alike = {stem(t): {stem(w) for w in ws} for t, ws in synonyms(question).items() if stem(t) not in hidden}
    # « MFA » n'est pas un nom propre manquant si le document écrit « multifacteur »
    said = {t for t, ws in alike.items() if t not in context and ws & context}
    q_ent = {t for t in q - q_gen - said if t not in hidden and (t in names or t in context)}
    unknown = len(q) - len(q_gen) - len(q_ent)
    # un mot inconnu au début (« quelle météo… ») ou à la fin (« … du jardinier ») porte le sujet
    order = [t for t in map(stem, _WORD.findall(_normalize(question))) if t in q]
    lost = {"inconnus_part": unknown / (len(q) or 1)} if unknown else {}
    for name, i in (("inconnu_debut", 0), ("inconnu_fin", -1)):
        if unknown and order[i] not in q_gen | q_ent | set(alike):
            lost[name] = 1.0
    if unknown and not q_gen and not said:
        lost["sujet_inconnu"] = 1.0                    # « météo à Rabat » : seul le lieu est reconnu
    q = q_gen | q_ent
    n, ne = len(q) or 1, len(q_ent) or 1
    cover = [len(q & b["stems"]) for b in parsed]
    ent_cover = [len(q_ent & b["stems"]) for b in parsed]
    best, best_ent = max(cover, default=0), max(ent_cover, default=0)
    for i, b in enumerate(parsed):
        base = {**lost, "biais": 1.0, "doc_couv": cover[i] / n, "titre_couv": len(q & b["title"]) / n,
                f"rang:{i}": 1.0, f"inconnus:{min(3, unknown)}": 1.0}
        if cover[i] == best:
            base["doc_meilleur"] = 1.0
        if q_ent:
            base["ent_doc"] = ent_cover[i] / ne
            base["ent_titre"] = len(q_ent & b["title"]) / ne
            base[f"ent_manque:{min(3, len(q_ent) - ent_cover[i])}"] = 1.0
            if ent_cover[i] == best_ent:
                base["ent_meilleur"] = 1.0
        else:
            base["ent_aucune"] = 1.0
        for j, s in enumerate(b["sents"]):
            f = dict(base)
            f["phr_couv"] = len(q & s["stems"]) / n
            f["ent_phr"] = len(q_ent & s["stems"]) / ne
            same = {t for t, ws in alike.items() if t not in s["stems"] and ws & s["stems"]}
            if same:                                   # « racheter » et « acquisition » se répondent
                f["syn_phr"] = len(same) / n
                f["syn_trouve"] = 1.0
            if q and not unknown and q <= s["stems"] | same:
                f["phr_complete"] = 1.0                # la phrase reprend toute la question
            f[f"pos:{min(j, 4)}"] = 1.0
            for sh in s["shapes"]:
                f["f:" + sh] = 1.0
                for t in wh:
                    f[f"i:{t}>{sh}"] = 1.0
                for t in q_gen:
                    f[f"m:{t}>{sh}"] = 1.0
            for t in q_gen:
                for u in s["stems"]:
                    if u in generic:
                        f[f"p:{t}>{u}"] = 1.0
            yield i, s, f


class TrainedReader:
    name = "extractive-trained"

    def __init__(self, model: dict):
        self.meta = model["meta"]
        self.generic = set(model["generic"])
        self.weights = model["weights"]
        self.margin = float(self.meta.get("margin", 0.0))

    @classmethod
    def load(cls, path: Path = MODEL_PATH) -> "TrainedReader":
        return cls(json.loads(path.read_text(encoding="utf-8")))

    def best(self, question: str, blocks: list[str]) -> tuple[str, str, float] | None:
        """(phrase, référence, score) ou None si aucune phrase ne bat le refus."""
        parsed, w = parse_blocks(blocks), self.weights
        top, top_score = None, self.margin             # l'option « refuser » vaut 0, plus la marge
        for i, s, f in features(question, parsed, self.generic):
            if "sujet_inconnu" in f:
                return None
            score = sum(w.get(k, 0.0) * v for k, v in f.items())
            if "inconnus:0" not in f:
                score -= CAUTION
            if score > top_score:
                top, top_score = (s["text"], parsed[i]["ref"], score), score
        return top

    def answer(self, question: str, context_blocks: list[str]) -> str:
        from .llm import REFUSAL
        hit = self.best(question, context_blocks)
        return f"{hit[0]} [{hit[1]}]" if hit else REFUSAL

    def describe(self) -> dict:
        return {"backend": "extractive", "model": self.name, **self.meta}
