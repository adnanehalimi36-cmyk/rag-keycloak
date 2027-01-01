"""Synonymes courants du vocabulaire d'entreprise, pour le mode léger (query.py et reader.py).

Uniquement des mots généraux : aucun nom propre, aucun chiffre, aucune réponse du corpus.
"""
from __future__ import annotations

from .embeddings import tokenize

# début de mot dans la question : mots équivalents dans les documents
_SYNONYMS = """
commercialis sortie sort disponible : lancement commercial
rachet rachat achet acquer acquis : acquisition rachat start-up
embauch recrut pourvoir : recrutement postes
cout coute couter : budget montant
bonus : part variable
gagne paye paie touche percoi remuner : salaire annuel brut
courriel mail joint : messagerie pièce jointe
machine heberg : serveur principal
indisponib sinistre panne coupure interruption : RTO reprise
irregularit erreur : anomalies audit
mfa : authentification multifacteur vérification
indemnit : prime transport
thesard chercheur : doctorants
lampe : luminaires
reduction rabais ristourne : remise
pub publicit promotion : campagne marketing
licenci supprim suppression : réorganisation postes
tribunal proces contentieux exige : litige
infect attaque cyberattaque : incident sécurité postes
backup copie restaurer : sauvegardes
visio reunion : visioconférence participants
vendu revenu ca : chiffre affaires
economi : gain énergétique
sanction : pénalité entretien
dejeuner restaurant manger bouche : repas
maison bosser : télétravail
deconnect activite : inactivité session coupée
fournisseur : contrat annuel
longueur : caractères
poids : taille maximale
societe boite entreprise : start-up
expiration expire : validité
imprimante imprime : impressions
effac garde garder archiv retention : conservation durée
"""
_RULES = [(key, tokenize(right)) for left, right in
          (line.split(" : ") for line in _SYNONYMS.strip().splitlines()) for key in left.split()]
_ENDINGS = ("", "s", "e", "es", "r", "nt")


def synonyms(question: str) -> dict[str, list[str]]:
    """{mot de la question: mots équivalents}, pour les seuls mots qui en ont."""
    out: dict[str, list[str]] = {}
    for tok in tokenize(question):
        for key, words in _RULES:
            if (len(key) >= 5 and tok.startswith(key)) or tok in {key + e for e in _ENDINGS}:
                known = out.setdefault(tok, [])
                known += [w for w in words if w not in known]
    return out
