"""Génération déterministe du corpus fictif de l'entreprise « Zenlum SA ».

Sorties (dans le dossier corpus/) :
  - documents.jsonl   : les documents (texte + métadonnées de droits)  -> ingérés
  - facts.jsonl       : la vérité terrain (un ou deux faits uniques par document)
                         -> jamais ingérée, sert uniquement à l'évaluation
  - rights_matrix.csv : la matrice de droits document par document

Toutes les données sont FICTIVES (exigence N3). La graine est fixée (N1) :
relancer le script produit exactement les mêmes fichiers.

Usage : python corpus/generate_corpus.py [--seed 42] [--scale 1.0]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent

# --------------------------------------------------------------------------
# Référentiels (identiques à app/rag/policy.py : ne pas les désynchroniser)
# --------------------------------------------------------------------------
DEPARTMENTS = {
    "RH": "Ressources humaines",
    "FIN": "Finance",
    "JUR": "Juridique",
    "RD": "Recherche et développement",
    "IT": "Informatique",
    "COM": "Commercial",
}
LEVELS = {1: "Public", 2: "Interne", 3: "Confidentiel"}

# Entités fictives partagées : elles créent des recoupements entre départements.
PROJECTS = ["Atlas", "Boréal", "Cobalt", "Éole", "Faro", "Granit", "Iris", "Kora",
            "Lumen", "Mistral", "Nacre", "Orion", "Pléiade", "Quartz", "Rivage",
            "Saphir", "Tamaris", "Ulysse", "Vega", "Zéphyr"]
CLIENTS = ["Kestrel Logistique", "Banque Alizé", "Groupe Tensift", "Medlog Santé",
           "Ciments du Rif", "Oasis Retail", "Nordwind Energy", "Port Méridien",
           "Clinique Argana", "Sahel Express", "Hôtels Azur Mogador", "Coopérative Agro Souss",
           "Textiles Ouarzazate", "Aéro Sebou", "Mutuelle Atlantide", "Laboratoires Ifrane"]
SUPPLIERS = ["Datavolt", "Sigma Câblage", "NetBridge", "Prism Cloud", "Logiref", "Opticom",
             "Ferrotec", "Lumicell", "Silica Parts", "Bureautik", "Securis", "Calypso Hosting"]
SITES = ["Casablanca", "Rabat", "Tanger", "Marrakech", "Agadir", "Fès"]
UNIVERSITIES = ["Université fictive de Tamuda", "Institut Polytechnique Anfa",
                "École d'ingénieurs de Volubilis", "Université Al Mizan"]
FIRST = ["Amine", "Salma", "Youssef", "Nadia", "Karim", "Leïla", "Omar", "Imane", "Hamza",
         "Sara", "Mehdi", "Kenza", "Rachid", "Yasmine", "Anas", "Houda", "Ilyas", "Meryem",
         "Tarik", "Zineb", "Adam", "Lina", "Walid", "Hiba"]
LAST = ["Benali", "El Idrissi", "Tazi", "Alaoui", "Bennis", "Chraibi", "Fassi", "Lahlou",
        "Mansouri", "Naciri", "Ouazzani", "Rami", "Sqalli", "Tahiri", "Zerouali", "Berrada",
        "Kettani", "Haddad", "Amrani", "Bouzid"]
JOBS = ["ingénieur logiciel", "ingénieure data", "technicien de maintenance",
        "chef de projet", "contrôleur de gestion", "juriste", "commercial grands comptes",
        "administrateur systèmes", "chargée de recrutement", "analyste financier",
        "responsable qualité", "acheteuse", "designer produit", "architecte cloud"]
EXEC_ROLES = ["directeur financier", "directrice des ressources humaines",
              "directeur commercial", "directrice juridique", "directeur R&D",
              "directeur des systèmes d'information"]
MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
          "septembre", "octobre", "novembre", "décembre"]
YEARS = [2025, 2026, 2027]


# --------------------------------------------------------------------------
# Outils
# --------------------------------------------------------------------------
class Ctx:
    """Porte le générateur aléatoire et garantit l'unicité des faits et des sujets."""

    def __init__(self, seed: int):
        self.rng = random.Random(seed)
        self.used_values: set[str] = set()
        self.used_subjects: set[tuple] = set()

    def pick(self, seq):
        return self.rng.choice(seq)

    def subject(self, *key) -> bool:
        """Réserve une combinaison de sujet (ex. ('teletravail', 'Tanger')).
        Renvoie False si déjà prise : deux documents ne doivent jamais répondre
        à la même question avec des valeurs différentes."""
        if key in self.used_subjects:
            return False
        self.used_subjects.add(key)
        return True

    def unique(self, make):
        """Tire une valeur jusqu'à ce qu'elle soit unique dans tout le corpus.
        L'unicité tient compte des sous-chaînes (« 3 postes » est contenu dans
        « 13 postes ») : sinon la détection automatique des fuites serait faussée."""
        for _ in range(2000):
            v = make()
            if not any(v in u or u in v for u in self.used_values):
                self.used_values.add(v)
                return v
        raise RuntimeError("Impossible de générer une valeur unique")

    # -- valeurs typées ----------------------------------------------------
    def amount(self, lo: int, hi: int, step: int = 1000, unit: str = "DH") -> str:
        return self.unique(lambda: f"{fmt_int(self.rng.randrange(lo, hi, step))} {unit}")

    def percent(self, lo: int, hi: int) -> str:
        return self.unique(lambda: f"{self.rng.randint(lo, hi)},{self.rng.randint(0, 9)} %")

    def integer(self, lo: int, hi: int, suffix: str) -> str:
        return self.unique(lambda: f"{self.rng.randint(lo, hi)} {suffix}")

    def date(self, years=YEARS) -> str:
        return self.unique(lambda: f"{self.rng.randint(1, 28)} {self.pick(MONTHS)} {self.pick(years)}")

    def person(self) -> str:
        return self.unique(lambda: f"{self.pick(FIRST)} {self.pick(LAST)}")

    def code(self, prefix: str) -> str:
        return self.unique(lambda: f"{prefix}-{self.rng.randint(1000, 9999)}")


def fmt_int(n: int) -> str:
    return f"{n:,}".replace(",", " ")


def fact(question: str, answer: str, paraphrase: str) -> dict:
    return {"question": question, "answer": answer, "paraphrase": paraphrase}


# Phrases d'accompagnement : elles rendent les documents moins artificiels
# et ajoutent du vocabulaire commun (donc des distracteurs) entre départements.
FILLERS = {
    "RH": [
        "Les managers sont invités à relayer cette information auprès de leurs équipes lors du prochain point hebdomadaire.",
        "Le service RH reste disponible pour toute question via le portail collaborateurs.",
        "Ce dispositif sera réévalué en fin d'année en concertation avec les représentants du personnel.",
        "Les collaborateurs en période d'essai sont concernés au même titre que les autres salariés.",
        "Un bilan intermédiaire sera présenté au comité de direction à la fin du semestre.",
    ],
    "FIN": [
        "Les montants sont exprimés hors taxes, sauf mention contraire.",
        "Le contrôle de gestion mettra à jour ces chiffres lors de la prochaine clôture mensuelle.",
        "Tout écart supérieur à 5 % par rapport au prévisionnel doit être justifié par écrit.",
        "Les engagements de dépenses restent soumis au circuit habituel de validation.",
        "Ces données seront consolidées dans le reporting du groupe.",
    ],
    "JUR": [
        "Ce document ne constitue pas un avis juridique opposable aux tiers.",
        "La direction juridique doit être consultée avant toute communication externe sur ce sujet.",
        "Les pièces justificatives sont archivées dans la gestion électronique des documents.",
        "Les délais indiqués courent à compter de la date de notification.",
        "Toute modification contractuelle doit faire l'objet d'un avenant signé.",
    ],
    "RD": [
        "Les résultats présentés sont préliminaires et doivent être confirmés par une seconde campagne d'essais.",
        "Le code source associé est versionné dans le dépôt interne de l'équipe.",
        "Une revue technique est planifiée avec les architectes à la fin du sprint.",
        "Les hypothèses de travail sont détaillées dans le cahier de laboratoire du projet.",
        "Les prototypes restent la propriété de Zenlum SA.",
    ],
    "IT": [
        "En cas de difficulté, ouvrez un ticket auprès du support informatique.",
        "Cette procédure s'applique à tous les postes gérés par la DSI.",
        "Les journaux techniques sont conservés conformément à la politique de sécurité.",
        "Les opérations de maintenance sont annoncées 48 heures à l'avance.",
        "Le respect de ces règles fait l'objet de contrôles réguliers.",
    ],
    "COM": [
        "Les tarifs s'entendent hors taxes et hors frais de livraison.",
        "L'équipe commerciale assure le suivi de la relation client après la signature.",
        "Les objectifs seront révisés lors de la revue commerciale trimestrielle.",
        "Les supports de présentation sont disponibles sur l'espace partagé de l'équipe.",
        "Les retours clients sont consignés dans l'outil de gestion de la relation client.",
    ],
}


# --------------------------------------------------------------------------
# Modèles de documents. Chaque modèle renvoie None si le sujet est déjà pris,
# sinon un dict : title, paragraphs, facts, departments (optionnel), doc_type.
# --------------------------------------------------------------------------
# ----------------------------- RH -----------------------------------------
def rh_teletravail(c: Ctx, level):
    site = c.pick(SITES)
    if not c.subject("teletravail", site):
        return None
    jours = c.unique(lambda: f"{c.rng.randint(4, 12)} jours de télétravail par mois")
    return dict(
        doc_type="Politique",
        title=f"Politique de télétravail – site de {site}",
        paragraphs=[
            f"La présente politique précise les modalités de télétravail applicables aux collaborateurs du site de {site}.",
            f"Chaque collaborateur du site de {site} peut bénéficier de {jours}, sous réserve de l'accord du responsable hiérarchique.",
            "Les jours de présence sur site sont fixés par chaque équipe afin de garantir les réunions collectives.",
            "Le collaborateur s'engage à disposer d'une connexion stable et d'un espace de travail adapté.",
        ],
        facts=[fact(f"Combien de jours de télétravail par mois sont autorisés sur le site de {site} ?", jours,
                    f"Sur le site de {site}, quelle est la limite mensuelle de travail à domicile ?")],
    )


def rh_formation(c: Ctx, level):
    site, year = c.pick(SITES), c.pick([2025, 2026])
    if not c.subject("formation", site, year):
        return None
    heures = c.integer(800, 9000, "heures")
    theme = c.pick(["la cybersécurité", "le management", "la sécurité au travail", "l'anglais professionnel", "l'analyse de données"])
    return dict(
        doc_type="Bilan",
        title=f"Bilan de formation {year} – site de {site}",
        paragraphs=[
            f"Ce bilan récapitule les actions de formation menées en {year} auprès des équipes du site de {site}.",
            f"Au total, {heures} de formation ont été dispensées sur le site de {site} en {year}.",
            f"La thématique la plus suivie a été {theme}, avec un taux de satisfaction globalement positif.",
            "Le plan de formation de l'année suivante sera construit à partir des entretiens annuels.",
        ],
        facts=[fact(f"Combien d'heures de formation ont été dispensées sur le site de {site} en {year} ?",
                    heures,
                    f"Quel volume horaire de formation le site de {site} a-t-il réalisé en {year} ?")],
    )


def rh_cr_cse(c: Ctx, level):
    site, year = c.pick(SITES), c.pick(YEARS)
    if not c.subject("prime_transport", site, year):
        return None
    prime = c.amount(150, 900, 10, "DH")
    date = c.date([year])
    return dict(
        doc_type="Compte rendu",
        title=f"Compte rendu du comité social – {site}, {date}",
        paragraphs=[
            f"Le comité social du site de {site} s'est réuni le {date} en présence de la direction et des représentants du personnel.",
            f"Après discussion, la prime mensuelle de transport des collaborateurs du site de {site} est portée à {prime} à compter de {year}.",
            "Les représentants ont également demandé un point d'étape sur l'aménagement des espaces de restauration.",
            "La prochaine réunion du comité est prévue dans trois mois.",
        ],
        facts=[fact(f"À combien la prime mensuelle de transport du site de {site} a-t-elle été portée pour {year} ?",
                    prime,
                    f"Quel est le nouveau montant de l'indemnité de transport mensuelle à {site} en {year} ?")],
    )


def rh_recrutement(c: Ctx, level):
    proj, year = c.pick(PROJECTS), c.pick([2026, 2027])
    if not c.subject("recrutement", proj, year):
        return None
    postes = c.integer(3, 40, "postes")
    job = c.pick(JOBS)
    budget = c.amount(200_000, 3_000_000, 10_000)
    facts = [fact(f"Combien de postes sont ouverts pour le projet {proj} dans le plan de recrutement {year} ?",
                  postes,
                  f"Quel est le nombre de recrutements prévus en {year} pour le projet {proj} ?")]
    paras = [
        f"Le plan de recrutement {year} prévoit l'ouverture de {postes} pour renforcer le projet {proj}.",
        f"Les profils prioritaires sont des postes de {job}, avec une prise de poste échelonnée sur l'année.",
    ]
    if level == 3:
        paras.append(f"L'enveloppe budgétaire dédiée à ces recrutements pour le projet {proj} s'élève à {budget}, charges comprises.")
        facts.append(fact(f"Quelle est l'enveloppe budgétaire des recrutements du projet {proj} en {year} ?",
                          budget,
                          f"Combien coûteront les embauches prévues pour {proj} en {year} ?"))
    paras.append("Les annonces seront diffusées sur le site carrières et auprès des écoles partenaires.")
    return dict(doc_type="Plan de recrutement", title=f"Plan de recrutement {year} – projet {proj}",
                paragraphs=paras, facts=facts)


def rh_remuneration(c: Ctx, level):
    role = c.pick(EXEC_ROLES)
    if not c.subject("salaire_exec", role):
        return None
    salaire = c.amount(600_000, 1_900_000, 5_000)
    bonus = c.percent(8, 35)
    return dict(
        doc_type="Note de rémunération",
        title=f"Rémunération du poste de {role}",
        paragraphs=[
            f"Cette note fixe la rémunération du poste de {role} pour l'exercice en cours.",
            f"Le salaire annuel brut du {role} est fixé à {salaire}.",
            f"Une part variable pouvant atteindre {bonus} du salaire de base est conditionnée aux objectifs annuels.",
            "Cette information est strictement réservée au comité des rémunérations.",
        ],
        facts=[fact(f"Quel est le salaire annuel brut du {role} ?", salaire,
                    f"Combien gagne le {role} par an, en brut ?"),
               fact(f"Quelle part variable maximale est prévue pour le {role} ?", bonus,
                    f"Quel pourcentage de bonus peut toucher le {role} ?")],
    )


def rh_grille(c: Ctx, level):
    job = c.pick(JOBS)
    site = c.pick(SITES)
    if not c.subject("grille", job, site):
        return None
    def make():
        lo = c.rng.randrange(90_000, 300_000, 5000)
        hi = lo + c.rng.randrange(40_000, 200_000, 5000)
        return f"entre {fmt_int(lo)} et {fmt_int(hi)} DH"
    rng_txt = c.unique(make)
    return dict(
        doc_type="Grille salariale",
        title=f"Grille salariale – {job}, {site}",
        paragraphs=[
            f"La fourchette de rémunération annuelle brute pour un poste de {job} sur le site de {site} se situe {rng_txt}.",
            "Le positionnement dans la fourchette dépend de l'expérience et de l'évaluation annuelle.",
            "Les grilles sont révisées chaque année après la négociation annuelle obligatoire.",
        ],
        facts=[fact(f"Quelle est la fourchette de salaire d'un poste de {job} à {site} ?", rng_txt,
                    f"Combien est payé un {job} sur le site de {site} ?")],
    )


def rh_disciplinaire(c: Ctx, level):
    person = c.person()
    date = c.date()
    sanction = c.pick(["un avertissement écrit", "une mise à pied de trois jours", "un blâme", "une mise à pied d'une journée"])
    motif = c.pick(["des retards répétés", "un manquement aux règles de sécurité",
                    "l'utilisation non autorisée d'un véhicule de service", "un comportement inapproprié en réunion"])
    return dict(
        doc_type="Dossier disciplinaire",
        title=f"Procédure disciplinaire – {person}",
        paragraphs=[
            f"Suite à l'entretien préalable du {date}, une sanction a été notifiée à {person} pour {motif}.",
            f"La sanction retenue à l'encontre de {person} est {sanction}.",
            "Le salarié a été informé de son droit de contester cette décision.",
        ],
        facts=[fact(f"À quelle date s'est tenu l'entretien préalable à la sanction de {person} ?", date,
                    f"Quand {person} a-t-il été convoqué à l'entretien disciplinaire ?")],
    )


def rh_reorg(c: Ctx, level):
    site, year = c.pick(SITES), c.pick([2026, 2027])
    if not c.subject("reorg", site, year):
        return None
    n = c.integer(6, 80, "postes")
    return dict(
        doc_type="Projet de réorganisation",
        title=f"Projet de réorganisation {year} – site de {site}",
        paragraphs=[
            f"Dans le cadre de l'adaptation de l'organisation, la direction étudie une réorganisation du site de {site} pour {year}.",
            f"Le scénario retenu prévoit la suppression de {n} sur le site de {site}, accompagnée d'un plan de reclassement.",
            "Ce projet n'a pas encore été présenté aux instances représentatives du personnel.",
        ],
        facts=[fact(f"Combien de postes la réorganisation {year} prévoit-elle de supprimer à {site} ?", n,
                    f"Quel est le nombre de suppressions de postes envisagées sur le site de {site} en {year} ?")],
    )


def rhfin_masse_salariale(c: Ctx, level):
    year = c.pick(YEARS)
    dept = c.pick(list(DEPARTMENTS.values()))
    if not c.subject("masse", year, dept):
        return None
    masse = c.amount(3_000_000, 40_000_000, 50_000)
    return dict(
        doc_type="Analyse de la masse salariale",
        departments_extra=["FIN"],
        title=f"Masse salariale {year} – département {dept}",
        paragraphs=[
            f"Cette analyse conjointe RH et Finance porte sur la masse salariale du département {dept} pour {year}.",
            f"La masse salariale chargée du département {dept} est estimée à {masse} pour {year}.",
            "Les augmentations individuelles et les recrutements prévus sont intégrés à cette estimation.",
        ],
        facts=[fact(f"À combien est estimée la masse salariale du département {dept} pour {year} ?", masse,
                    f"Quel est le coût salarial total prévu en {year} pour le département {dept} ?")],
    )


# ----------------------------- FIN ----------------------------------------
def fin_resultats(c: Ctx, level):
    year, q = c.pick([2025, 2026]), c.pick(["T1", "T2", "T3", "T4"])
    if not c.subject("ca", year, q):
        return None
    ca = c.amount(40_000_000, 160_000_000, 100_000)
    croissance = c.percent(1, 18)
    return dict(
        doc_type="Communiqué financier",
        title=f"Résultats financiers {q} {year}",
        paragraphs=[
            f"Zenlum SA publie ses résultats pour le {q} {year}.",
            f"Le chiffre d'affaires du {q} {year} s'établit à {ca}, en progression de {croissance} sur un an.",
            "Cette croissance est portée par les solutions d'efficacité énergétique et les services associés.",
        ],
        facts=[fact(f"Quel est le chiffre d'affaires de Zenlum au {q} {year} ?", ca,
                    f"Combien Zenlum a-t-elle facturé au cours du {q} {year} ?")],
    )


def fin_suivi_projet(c: Ctx, level):
    proj, year = c.pick(PROJECTS), c.pick(YEARS)
    if not c.subject("suivi", proj, year):
        return None
    taux = c.percent(10, 95)
    return dict(
        doc_type="Suivi budgétaire",
        title=f"Suivi budgétaire du projet {proj} – {year}",
        paragraphs=[
            f"Le contrôle de gestion présente l'état d'avancement financier du projet {proj} pour {year}.",
            f"À la date de ce suivi, {taux} du budget annuel du projet {proj} a été consommé.",
            "Les principaux postes de dépenses sont la sous-traitance, le matériel de test et les déplacements.",
        ],
        facts=[fact(f"Quel pourcentage du budget {year} du projet {proj} a été consommé ?", taux,
                    f"Où en est la consommation budgétaire du projet {proj} en {year} ?")],
    )


def fin_notes_frais(c: Ctx, level):
    site = c.pick(SITES)
    if not c.subject("frais", site):
        return None
    plafond = c.amount(150, 600, 5, "DH")
    return dict(
        doc_type="Procédure",
        title=f"Procédure de remboursement des notes de frais – missions à {site}",
        paragraphs=[
            f"Cette procédure s'applique aux collaborateurs en déplacement professionnel à {site}.",
            f"Le plafond de remboursement d'un repas lors d'une mission à {site} est fixé à {plafond}.",
            "Les justificatifs originaux doivent être transmis dans un délai de trente jours.",
        ],
        facts=[fact(f"Quel est le plafond de remboursement d'un repas en mission à {site} ?", plafond,
                    f"Combien peut-on se faire rembourser pour un repas lors d'un déplacement à {site} ?")],
    )


def fin_acquisition(c: Ctx, level):
    target = c.unique(lambda: f"{c.pick(['Volt', 'Nova', 'Sol', 'Terra', 'Lux', 'Hydra', 'Cyber', 'Agri'])}"
                              f"{c.pick(['ïa', 'tec', 'line', 'nexa', 'grid', 'wave', 'soft', 'labs'])}")
    prix = c.amount(5_000_000, 120_000_000, 250_000)
    return dict(
        doc_type="Note d'investissement",
        title=f"Projet d'acquisition de la start-up {target}",
        paragraphs=[
            f"La direction financière étudie l'acquisition de la start-up {target}, spécialisée dans les technologies énergétiques.",
            f"L'offre envisagée pour le rachat de {target} est de {prix}, payable en deux tranches.",
            "Ce projet est soumis à une obligation stricte de confidentialité jusqu'à la signature.",
        ],
        facts=[fact(f"Quel montant Zenlum envisage-t-elle de payer pour racheter {target} ?", prix,
                    f"Quel est le prix de l'offre d'acquisition de la start-up {target} ?")],
    )


def fin_audit(c: Ctx, level):
    site, year = c.pick(SITES), c.pick([2025, 2026])
    if not c.subject("audit", site, year):
        return None
    montant = c.amount(20_000, 900_000, 500)
    return dict(
        doc_type="Rapport d'audit interne",
        title=f"Audit interne {year} – achats du site de {site}",
        paragraphs=[
            f"L'audit interne a examiné le processus d'achat du site de {site} pour l'exercice {year}.",
            f"Des anomalies de facturation d'un montant total de {montant} ont été identifiées sur le site de {site}.",
            "Des recommandations ont été formulées pour renforcer la séparation des tâches.",
        ],
        facts=[fact(f"Quel montant d'anomalies l'audit {year} a-t-il relevé sur les achats de {site} ?", montant,
                    f"À combien s'élèvent les irrégularités de facturation trouvées à {site} en {year} ?")],
    )


def fin_budget_dept(c: Ctx, level):
    dept, year = c.pick(list(DEPARTMENTS.values())), c.pick([2026, 2027])
    if not c.subject("budget_dept", dept, year):
        return None
    budget = c.amount(1_000_000, 25_000_000, 50_000)
    return dict(
        doc_type="Budget prévisionnel",
        title=f"Budget prévisionnel {year} – département {dept}",
        paragraphs=[
            f"Le budget prévisionnel de fonctionnement du département {dept} pour {year} a été arrêté en comité.",
            f"Il s'élève à {budget} hors masse salariale.",
            "Les investissements exceptionnels feront l'objet d'une demande séparée.",
        ],
        facts=[fact(f"Quel est le budget de fonctionnement {year} du département {dept} ?", budget,
                    f"Combien le département {dept} pourra-t-il dépenser en fonctionnement en {year} ?")],
    )


# ----------------------------- JUR ----------------------------------------
def jur_rgpd(c: Ctx, level):
    data = c.pick(["candidatures non retenues", "enregistrements de vidéosurveillance", "journaux de connexion",
                   "dossiers clients inactifs", "badges d'accès", "évaluations annuelles",
                   "appels du service client", "données de prospection"])
    if not c.subject("retention", data):
        return None
    duree = c.unique(lambda: f"{c.rng.randint(1, 60)} mois")
    return dict(
        doc_type="Politique de conformité",
        title=f"Durée de conservation des données – {data}",
        paragraphs=[
            "Conformément à la réglementation sur la protection des données personnelles, Zenlum SA fixe des durées de conservation limitées.",
            f"Les {data} sont conservés pendant {duree}, puis supprimés ou anonymisés.",
            "Le délégué à la protection des données veille à l'application de cette règle.",
        ],
        facts=[fact(f"Combien de temps les {data} sont-ils conservés ?", duree,
                    f"Quelle est la durée de conservation applicable aux {data} ?")],
    )


def jur_ethique(c: Ctx, level):
    sujet = c.pick(["cadeaux reçus de fournisseurs", "invitations à des événements", "cadeaux offerts à des clients",
                    "repas d'affaires avec des partenaires publics"])
    if not c.subject("ethique", sujet):
        return None
    seuil = c.amount(200, 3000, 50, "DH")
    return dict(
        doc_type="Charte éthique",
        title=f"Charte anticorruption – {sujet}",
        paragraphs=[
            "La charte éthique de Zenlum SA s'applique à l'ensemble des collaborateurs et des mandataires.",
            f"Pour les {sujet}, la valeur maximale autorisée sans déclaration préalable est de {seuil}.",
            "Au-delà de ce seuil, une déclaration doit être faite auprès de la direction juridique.",
        ],
        facts=[fact(f"Quel est le seuil autorisé sans déclaration pour les {sujet} ?", seuil,
                    f"À partir de quelle valeur faut-il déclarer les {sujet} ?")],
    )


def jurcom_contrat(c: Ctx, level):
    client = c.pick(CLIENTS)
    if not c.subject("contrat", client):
        return None
    montant = c.amount(500_000, 30_000_000, 10_000)
    duree = c.pick(["vingt-quatre mois", "trente-six mois", "quarante-huit mois", "soixante mois"])
    penalite = c.percent(1, 15)
    paras = [
        f"Le contrat-cadre entre Zenlum SA et {client} porte sur la fourniture et la maintenance de solutions d'éclairage intelligent.",
        f"Le montant total du contrat avec {client} est de {montant} sur une durée de {duree}.",
    ]
    facts = [fact(f"Quel est le montant total du contrat signé avec {client} ?", montant,
                  f"Pour combien Zenlum s'est-elle engagée contractuellement avec {client} ?")]
    if level == 3:
        paras.append(f"En cas de retard de livraison, une pénalité de {penalite} du montant annuel est applicable.")
        facts.append(fact(f"Quelle pénalité de retard est prévue dans le contrat avec {client} ?", penalite,
                          f"Quel pourcentage de pénalité s'applique si Zenlum livre en retard chez {client} ?"))
    paras.append("Le contrat est renouvelable par tacite reconduction, sauf dénonciation trois mois avant l'échéance.")
    return dict(doc_type="Contrat client", departments_extra=["COM"],
                title=f"Contrat-cadre Zenlum – {client}", paragraphs=paras, facts=facts)


def jur_litige(c: Ctx, level):
    adverse = c.pick(CLIENTS + SUPPLIERS)
    if not c.subject("litige", adverse):
        return None
    montant = c.amount(100_000, 15_000_000, 5_000)
    tribunal = c.pick(["tribunal de commerce de Casablanca", "tribunal de commerce de Rabat",
                       "tribunal de commerce de Tanger", "tribunal de commerce de Marrakech"])
    return dict(
        doc_type="Note contentieuse",
        title=f"Contentieux Zenlum contre {adverse}",
        paragraphs=[
            f"Un litige oppose Zenlum SA à {adverse} concernant l'exécution d'un marché.",
            f"La partie adverse {adverse} réclame {montant} de dommages et intérêts devant le {tribunal}.",
            "La direction juridique estime le risque de condamnation comme modéré.",
        ],
        facts=[fact(f"Quel montant {adverse} réclame-t-il à Zenlum dans le contentieux en cours ?", montant,
                    f"Combien de dommages et intérêts sont demandés par {adverse} ?")],
    )


def jurrd_brevet(c: Ctx, level):
    proj = c.pick(PROJECTS)
    if not c.subject("brevet", proj):
        return None
    num = c.code("ZBR")
    date = c.date([2025, 2026])
    return dict(
        doc_type="Dépôt de brevet",
        departments_extra=["RD"],
        title=f"Dépôt de brevet – innovation du projet {proj}",
        paragraphs=[
            f"La direction juridique et l'équipe R&D ont préparé le dépôt de brevet protégeant l'innovation principale du projet {proj}.",
            f"La demande a été enregistrée sous le numéro {num} le {date}.",
            "Aucune communication publique ne doit intervenir avant la publication de la demande.",
        ],
        facts=[fact(f"Sous quel numéro le brevet du projet {proj} a-t-il été déposé ?", num,
                    f"Quel est le numéro de dépôt de la demande de brevet liée à {proj} ?")],
    )


def jur_avis(c: Ctx, level):
    sujet = c.pick(["la sous-traitance à l'étranger", "l'utilisation de logiciels libres dans les produits",
                    "la signature électronique des contrats", "les clauses de non-concurrence",
                    "l'hébergement des données dans le cloud", "les partenariats avec des universités"])
    if not c.subject("avis", sujet):
        return None
    ref = c.code("AJ")
    delai = c.integer(5, 45, "jours ouvrés")
    return dict(
        doc_type="Avis juridique",
        title=f"Avis juridique {ref} sur {sujet}",
        paragraphs=[
            f"La direction juridique a été saisie d'une question portant sur {sujet}.",
            f"Elle recommande une validation juridique préalable, dont le délai de traitement est de {delai}.",
            "Les équipes opérationnelles doivent anticiper ce délai dans leurs plannings.",
        ],
        facts=[fact(f"Quel délai de validation juridique est recommandé pour {sujet} ?", delai,
                    f"Combien de temps prend la validation juridique concernant {sujet} ?")],
    )


# ----------------------------- RD -----------------------------------------
def rd_annonce(c: Ctx, level):
    proj = c.pick(PROJECTS)
    if not c.subject("annonce", proj):
        return None
    date = c.unique(lambda: f"{c.pick(['T1', 'T2', 'T3', 'T4'])} {c.pick([2027, 2028, 2029, 2030])}")
    objectif = c.pick(["réduire la consommation électrique des bâtiments tertiaires",
                       "piloter l'éclairage public à distance", "optimiser le stockage d'énergie solaire",
                       "détecter les pannes des équipements par apprentissage automatique",
                       "mesurer la qualité de l'air dans les entrepôts"])
    return dict(
        doc_type="Fiche projet",
        title=f"Présentation du projet {proj}",
        paragraphs=[
            f"Le projet {proj} vise à {objectif}.",
            f"Le lancement commercial de {proj} est prévu au {date}.",
            "Le projet mobilise des compétences en électronique, en logiciel embarqué et en science des données.",
        ],
        facts=[fact(f"Quand le lancement commercial du projet {proj} est-il prévu ?", date,
                    f"À quelle période {proj} doit-il être commercialisé ?")],
    )


def rd_avancement(c: Ctx, level):
    proj = c.pick(PROJECTS)
    if not c.subject("avancement", proj):
        return None
    taux = c.percent(55, 99)
    jalon = c.pick(["la validation du prototype", "les essais en conditions réelles",
                    "l'intégration de la carte électronique", "la certification préliminaire"])
    return dict(
        doc_type="Rapport d'avancement",
        title=f"Rapport d'avancement technique – projet {proj}",
        paragraphs=[
            f"L'équipe du projet {proj} a atteint le jalon consacré à {jalon}.",
            f"Le taux de réussite des tests d'intégration du projet {proj} atteint {taux}.",
            "Les anomalies restantes sont suivies dans l'outil de gestion des tickets de l'équipe.",
        ],
        facts=[fact(f"Quel est le taux de réussite des tests d'intégration du projet {proj} ?", taux,
                    f"Quel pourcentage des tests d'intégration de {proj} passe avec succès ?")],
    )


def rd_resultats(c: Ctx, level):
    proj = c.pick(PROJECTS)
    if not c.subject("resultats", proj):
        return None
    gain = c.percent(5, 45)
    algo = c.pick(["un modèle de régression par gradient boosting", "un réseau de neurones convolutif léger",
                   "un filtre de Kalman étendu", "un algorithme de clustering hiérarchique",
                   "un modèle de séries temporelles saisonnier"])
    return dict(
        doc_type="Résultats expérimentaux",
        title=f"Résultats expérimentaux confidentiels – projet {proj}",
        paragraphs=[
            f"Les essais du projet {proj} reposent sur {algo}.",
            f"Le gain d'efficacité énergétique mesuré pour le projet {proj} est de {gain} par rapport à la solution actuelle.",
            "Ces résultats constituent un avantage concurrentiel et ne doivent pas être diffusés.",
        ],
        facts=[fact(f"Quel gain d'efficacité énergétique a été mesuré pour le projet {proj} ?", gain,
                    f"De combien le projet {proj} améliore-t-il l'efficacité énergétique ?")],
    )


def rdfin_budget(c: Ctx, level):
    proj, year = c.pick(PROJECTS), c.pick([2026, 2027])
    if not c.subject("budget_proj", proj, year):
        return None
    budget = c.amount(1_000_000, 30_000_000, 50_000)
    return dict(
        doc_type="Budget de projet",
        departments_extra=["FIN"],
        title=f"Budget R&D {year} – projet {proj}",
        paragraphs=[
            f"Le budget R&D alloué au projet {proj} pour {year} a été validé par le comité d'investissement.",
            f"Il s'élève à {budget}, dont environ 40 % consacrés au personnel.",
            "Une réserve pour aléas est conservée au niveau de la direction R&D.",
        ],
        facts=[fact(f"Quel est le budget R&D alloué au projet {proj} pour {year} ?", budget,
                    f"Combien la R&D a-t-elle obtenu pour financer {proj} en {year} ?")],
    )


def rd_partenariat(c: Ctx, level):
    uni, proj = c.pick(UNIVERSITIES), c.pick(PROJECTS)
    if not c.subject("partenariat", uni, proj):
        return None
    doctorants = c.unique(lambda: f"{c.rng.randint(2, 14)} doctorants")
    return dict(
        doc_type="Convention de recherche",
        title=f"Partenariat de recherche avec {uni} – projet {proj}",
        paragraphs=[
            f"Zenlum SA et {uni} ont signé une convention de recherche dans le cadre du projet {proj}.",
            f"La convention prévoit l'accueil de {doctorants} dans les laboratoires de Zenlum pour le projet {proj}.",
            "Les publications scientifiques sont soumises à une relecture préalable.",
        ],
        facts=[fact(f"Combien de doctorants de {uni} sont accueillis pour le projet {proj} ?", doctorants,
                    f"Quel est le nombre de doctorants prévus par la convention avec {uni} sur {proj} ?")],
    )


def rd_veille(c: Ctx, level):
    techno = c.pick(["les batteries sodium-ion", "les capteurs LoRaWAN", "les LED à très haut rendement",
                     "l'IA embarquée sur microcontrôleur", "les jumeaux numériques de bâtiments",
                     "les panneaux photovoltaïques bifaciaux", "les protocoles Matter", "l'hydrogène vert"])
    if not c.subject("veille", techno):
        return None
    horizon = c.unique(lambda: f"{c.rng.randint(2, 9)} ans")
    return dict(
        doc_type="Note de veille",
        title=f"Note de veille technologique – {techno}",
        paragraphs=[
            f"Cette note fait le point sur {techno} et leur intérêt pour l'offre de Zenlum.",
            f"L'équipe estime que {techno} atteindront une maturité industrielle d'ici {horizon}.",
            "Une étude de faisabilité pourra être lancée si un client pilote se manifeste.",
        ],
        facts=[fact(f"Dans quel horizon l'équipe estime-t-elle que {techno} seront matures ?", horizon,
                    f"Quand {techno} devraient-elles atteindre une maturité industrielle selon la veille ?")],
    )


# ----------------------------- IT -----------------------------------------
def it_guide(c: Ctx, level):
    sujet = c.pick(["mots de passe", "VPN", "messagerie", "postes nomades", "impression sécurisée",
                    "clés USB", "authentification multifacteur", "visioconférence"])
    if not c.subject("guide", sujet):
        return None
    # sujet -> (bornes, unité, phrase du guide, question, paraphrase)
    regles = {
        "mots de passe": ((10, 24), "caractères", "Un mot de passe doit contenir au moins {v}.",
                          "Quelle longueur minimale doit avoir un mot de passe ?",
                          "Combien de caractères faut-il au minimum dans un mot de passe ?"),
        "VPN": ((2, 12), "heures d'inactivité", "La session VPN est automatiquement coupée après {v}.",
                "Après combien d'heures d'inactivité la session VPN est-elle coupée ?",
                "Au bout de combien de temps sans activité le VPN se déconnecte-t-il ?"),
        "messagerie": ((10, 40), "Mo par pièce jointe", "La taille maximale autorisée est de {v}.",
                       "Quelle est la taille maximale d'une pièce jointe dans la messagerie ?",
                       "Quel poids maximal peut avoir un fichier joint à un courriel ?"),
        "postes nomades": ((7, 30), "jours sans connexion", "Un ordinateur portable ne doit pas rester plus de {v} au réseau de l'entreprise.",
                           "Combien de jours un ordinateur portable peut-il rester sans se connecter au réseau ?",
                           "Quelle durée maximale sans connexion au réseau est tolérée pour un portable ?"),
        "impression sécurisée": ((12, 72), "heures de conservation", "Les travaux d'impression non récupérés sont supprimés après {v}.",
                                 "Au bout de combien d'heures les impressions non récupérées sont-elles supprimées ?",
                                 "Combien de temps une impression en attente est-elle conservée ?"),
        "clés USB": ((16, 256), "Go maximum", "Seules les clés USB chiffrées d'une capacité de {v} sont autorisées.",
                     "Quelle capacité maximale est autorisée pour les clés USB ?",
                     "Quelle taille de clé USB est permise au maximum ?"),
        "authentification multifacteur": ((2, 15), "minutes de validité", "Le code de vérification dispose de {v}.",
                                          "Combien de minutes le code d'authentification multifacteur reste-t-il valable ?",
                                          "Quelle est la durée de validité d'un code MFA ?"),
        "visioconférence": ((50, 500), "participants au maximum", "Une réunion en visioconférence peut accueillir {v}.",
                            "Combien de participants une visioconférence peut-elle accueillir au maximum ?",
                            "Quelle est la capacité maximale d'une réunion en visioconférence ?"),
    }
    (lo, hi), unit, phrase, q, para = regles[sujet]
    v = c.unique(lambda: f"{c.rng.randint(lo, hi)} {unit}")
    return dict(
        doc_type="Guide utilisateur",
        title=f"Guide utilisateur – {sujet}",
        paragraphs=[
            f"Ce guide rappelle les bonnes pratiques à respecter concernant : {sujet}.",
            phrase.format(v=v),
            "Le non-respect de ces règles peut entraîner une suspension temporaire de l'accès.",
        ],
        facts=[fact(q, v, para)],
    )


def it_sauvegarde(c: Ctx, level):
    sys = c.pick(["l'ERP", "la messagerie", "le serveur de fichiers", "la base clients", "l'outil de paie",
                  "le dépôt de code", "l'intranet", "la plateforme IoT"])
    if not c.subject("sauvegarde", sys):
        return None
    heure = c.unique(lambda: f"{c.rng.randint(0, 5)} h {c.pick(['00', '15', '30', '45'])}")
    retention = c.integer(7, 365, "jours")
    return dict(
        doc_type="Procédure d'exploitation",
        title=f"Procédure de sauvegarde – {sys}",
        paragraphs=[
            f"La sauvegarde complète de {sys} est lancée chaque nuit à {heure}.",
            f"Les sauvegardes de {sys} sont conservées pendant {retention}.",
            "Un test de restauration est réalisé chaque trimestre.",
        ],
        facts=[fact(f"Pendant combien de temps les sauvegardes de {sys} sont-elles conservées ?", retention,
                    f"Quelle est la durée de rétention des sauvegardes de {sys} ?")],
    )


def it_incident(c: Ctx, level):
    date = c.date([2025, 2026])
    postes = c.integer(3, 400, "postes")
    vecteur = c.pick(["un courriel d'hameçonnage", "une clé USB infectée", "une vulnérabilité du VPN",
                      "un mot de passe réutilisé", "un logiciel non mis à jour"])
    site = c.pick(SITES)
    return dict(
        doc_type="Rapport d'incident de sécurité",
        title=f"Rapport d'incident de sécurité du {date} – {site}",
        paragraphs=[
            f"Le {date}, un incident de sécurité a été détecté sur le site de {site}.",
            f"L'attaque a débuté par {vecteur} et a touché {postes} avant d'être contenue.",
            "Les mots de passe concernés ont été réinitialisés et les postes réinstallés.",
        ],
        facts=[fact(f"Combien de postes ont été touchés par l'incident de sécurité du {date} à {site} ?", postes,
                    f"Quel est le nombre de machines affectées lors de l'incident du {date} sur le site de {site} ?")],
    )


def it_pca(c: Ctx, level):
    sys = c.pick(["l'ERP", "la messagerie", "la plateforme IoT", "le site e-commerce", "l'outil de paie",
                  "la téléphonie", "la base clients"])
    if not c.subject("pca", sys):
        return None
    rto = c.integer(1, 72, "heures")
    secours = c.pick(SITES)
    return dict(
        doc_type="Plan de continuité",
        title=f"Plan de continuité d'activité – {sys}",
        paragraphs=[
            f"Le plan de continuité définit la reprise de {sys} en cas de sinistre majeur.",
            f"La durée maximale d'interruption admissible (RTO) de {sys} est de {rto}.",
            f"Le basculement s'effectue vers le centre de secours de {secours}.",
        ],
        facts=[fact(f"Quel est le RTO de {sys} dans le plan de continuité ?", rto,
                    f"Combien de temps {sys} peut-il rester indisponible au maximum en cas de sinistre ?")],
    )


def itfin_fournisseur(c: Ctx, level):
    four = c.pick(SUPPLIERS)
    if not c.subject("fournisseur_it", four):
        return None
    cout = c.amount(50_000, 4_000_000, 1_000)
    return dict(
        doc_type="Contrat fournisseur",
        departments_extra=["FIN"],
        title=f"Contrat de services informatiques – {four}",
        paragraphs=[
            f"La DSI a renouvelé le contrat de services informatiques avec le fournisseur {four}.",
            f"Le coût annuel du contrat {four} est de {cout}.",
            "Le niveau de service prévoit une disponibilité mensuelle minimale de 99,5 %.",
        ],
        facts=[fact(f"Quel est le coût annuel du contrat informatique avec {four} ?", cout,
                    f"Combien Zenlum paie-t-elle chaque année au fournisseur {four} ?")],
    )


def it_architecture(c: Ctx, level):
    sys = c.pick(["l'ERP", "la messagerie", "la plateforme IoT", "le site e-commerce", "l'outil de paie",
                  "l'intranet", "le dépôt de code", "la base clients"])
    if not c.subject("archi", sys):
        return None
    serveur = c.unique(lambda: f"srv-{c.pick(['cas', 'rab', 'tng', 'mrk'])}-{c.rng.randint(10, 99)}")
    return dict(
        doc_type="Dossier d'architecture",
        title=f"Dossier d'architecture technique – {sys}",
        paragraphs=[
            f"Ce dossier décrit l'architecture technique de {sys}.",
            f"Le serveur principal hébergeant {sys} est {serveur}, placé dans une zone réseau isolée.",
            "Les accès d'administration passent obligatoirement par le bastion.",
        ],
        facts=[fact(f"Quel est le nom du serveur principal hébergeant {sys} ?", serveur,
                    f"Sur quelle machine {sys} est-il hébergé ?")],
    )


# ----------------------------- COM ----------------------------------------
def com_produit(c: Ctx, level):
    proj = c.pick(PROJECTS)
    if not c.subject("produit", proj):
        return None
    prix = c.amount(900, 60_000, 10, "DH")
    return dict(
        doc_type="Fiche produit",
        title=f"Fiche produit – gamme {proj}",
        paragraphs=[
            f"La gamme {proj} est la nouvelle offre de Zenlum destinée aux entreprises.",
            f"Le prix public de lancement du pack de base {proj} est de {prix} par site.",
            "Une démonstration peut être organisée sur demande auprès de l'équipe commerciale.",
        ],
        facts=[fact(f"Quel est le prix public du pack de base {proj} ?", prix,
                    f"Combien coûte le pack de base de la gamme {proj} ?")],
    )


def com_proposition(c: Ctx, level):
    client = c.pick(CLIENTS)
    if not c.subject("proposition", client):
        return None
    remise = c.percent(3, 30)
    return dict(
        doc_type="Proposition commerciale",
        title=f"Proposition commerciale – {client}",
        paragraphs=[
            f"Zenlum SA a remis une proposition commerciale à {client} pour la rénovation de son éclairage.",
            f"La remise accordée à {client} sur le tarif catalogue est de {remise}.",
            "La proposition est valable quatre-vingt-dix jours.",
        ],
        facts=[fact(f"Quelle remise a été proposée à {client} ?", remise,
                    f"Quel rabais sur le catalogue Zenlum a-t-elle consenti à {client} ?")],
    )


def com_previsions(c: Ctx, level):
    site, year = c.pick(SITES), c.pick([2026, 2027])
    if not c.subject("prev", site, year):
        return None
    objectif = c.amount(5_000_000, 90_000_000, 100_000)
    return dict(
        doc_type="Prévisions de ventes",
        title=f"Prévisions de ventes {year} – région de {site}",
        paragraphs=[
            f"La direction commerciale a fixé les objectifs de la région de {site} pour {year}.",
            f"L'objectif de chiffre d'affaires de la région de {site} est de {objectif} pour {year}.",
            "Ces objectifs servent de base au calcul de la rémunération variable des commerciaux.",
        ],
        facts=[fact(f"Quel est l'objectif de chiffre d'affaires de la région de {site} pour {year} ?", objectif,
                    f"Combien la région de {site} doit-elle vendre en {year} ?")],
    )


def com_visite(c: Ctx, level):
    client = c.pick(CLIENTS)
    if not c.subject("visite", client):
        return None
    date = c.date([2026])
    besoin = c.unique(lambda: f"{c.rng.randint(20, 900)} luminaires")
    return dict(
        doc_type="Compte rendu de visite",
        title=f"Compte rendu de visite client – {client}, {date}",
        paragraphs=[
            f"L'équipe commerciale a rencontré {client} le {date}.",
            f"Le client {client} a exprimé un besoin de remplacement de {besoin} sur ses sites.",
            "Une proposition chiffrée sera envoyée sous deux semaines.",
        ],
        facts=[fact(f"Combien de luminaires {client} souhaite-t-il remplacer ?", besoin,
                    f"Quel volume de remplacement d'éclairage {client} a-t-il demandé ?")],
    )


def com_marketing(c: Ctx, level):
    proj, year = c.pick(PROJECTS), c.pick([2026, 2027])
    if not c.subject("marketing", proj, year):
        return None
    budget = c.amount(80_000, 3_000_000, 5_000)
    canal = c.pick(["les salons professionnels", "les réseaux sociaux professionnels", "les webinaires",
                    "la presse spécialisée", "les partenaires installateurs"])
    return dict(
        doc_type="Plan marketing",
        title=f"Plan marketing {year} – lancement {proj}",
        paragraphs=[
            f"Le plan marketing {year} accompagne le lancement de l'offre {proj}.",
            f"Le budget de la campagne {proj} pour {year} est de {budget}, principalement investi dans {canal}.",
            "Les indicateurs suivis sont le nombre de prospects qualifiés et le coût par contact.",
        ],
        facts=[fact(f"Quel est le budget de la campagne marketing {proj} pour {year} ?", budget,
                    f"Combien est investi dans la campagne de lancement de {proj} en {year} ?")],
    )


def com_tarifs(c: Ctx, level):
    client = c.pick(CLIENTS)
    if not c.subject("tarif_nego", client):
        return None
    prix = c.amount(300, 5000, 5, "DH")
    return dict(
        doc_type="Grille tarifaire négociée",
        title=f"Grille tarifaire négociée – {client}",
        paragraphs=[
            f"Cette grille fixe les prix négociés avec {client} pour l'année en cours.",
            f"Le prix unitaire négocié d'un luminaire connecté pour {client} est de {prix}.",
            "Ces conditions ne doivent en aucun cas être communiquées à d'autres clients.",
        ],
        facts=[fact(f"Quel est le prix unitaire négocié d'un luminaire connecté pour {client} ?", prix,
                    f"À quel tarif unitaire {client} achète-t-il les luminaires connectés ?")],
    )


# --------------------------------------------------------------------------
# Plan de génération : (modèle, niveaux possibles, quota) par département.
# --------------------------------------------------------------------------
PLAN = {
    "RH": [(rh_teletravail, [1], 6), (rh_formation, [1, 2], 8), (rh_cr_cse, [2], 9),
           (rh_recrutement, [2, 3], 9), (rh_remuneration, [3], 5), (rh_grille, [3], 7),
           (rh_disciplinaire, [3], 4), (rh_reorg, [3], 3), (rhfin_masse_salariale, [3], 4)],
    "FIN": [(fin_resultats, [1], 8), (fin_notes_frais, [1], 6), (fin_suivi_projet, [2], 14),
            (fin_budget_dept, [2, 3], 9), (fin_acquisition, [3], 6), (fin_audit, [3], 7)],
    "JUR": [(jur_rgpd, [1], 8), (jur_ethique, [1], 4), (jur_avis, [2], 6),
            (jurcom_contrat, [2, 3], 14), (jur_litige, [3], 10), (jurrd_brevet, [3], 10)],
    "RD": [(rd_annonce, [1], 14), (rd_veille, [1, 2], 8), (rd_avancement, [2], 12),
           (rd_partenariat, [2], 6), (rd_resultats, [3], 8), (rdfin_budget, [3], 9)],
    "IT": [(it_guide, [1], 8), (it_sauvegarde, [2], 8), (it_architecture, [2, 3], 8),
           (itfin_fournisseur, [2], 10), (it_incident, [3], 10), (it_pca, [3], 7)],
    "COM": [(com_produit, [1], 14), (com_visite, [2], 10), (com_proposition, [2], 10),
            (com_marketing, [2], 9), (com_previsions, [3], 7), (com_tarifs, [3], 6)],
}


# Documents rédigés à la main pour la démonstration A4 (même question, réponses
# différentes et justes selon le rôle). Ils portent sur le projet « Hélios ».
DEMO_DOCS = [
    dict(departments=["RD"], level=1, doc_type="Fiche projet", title="Présentation du projet Hélios",
         paragraphs=["Hélios est la future plateforme de gestion énergétique intelligente de Zenlum SA.",
                     "Le lancement commercial d'Hélios est prévu au troisième trimestre 2027.",
                     "Le projet s'adresse aux gestionnaires de parcs immobiliers tertiaires."],
         facts=[fact("Quand le lancement commercial du projet Hélios est-il prévu ?", "troisième trimestre 2027",
                     "À quelle date Hélios doit-il être commercialisé ?")]),
    dict(departments=["RD"], level=2, doc_type="Rapport d'avancement", title="Hélios – point d'étape de la phase pilote",
         paragraphs=["La phase pilote d'Hélios est déployée sur trois sites : Casablanca, Tanger et Agadir.",
                     "L'équipe projet Hélios compte actuellement 12 ingénieurs.",
                     "Les premiers retours des sites pilotes sont jugés encourageants."],
         facts=[fact("Combien d'ingénieurs travaillent sur le projet Hélios ?", "12 ingénieurs",
                     "Quelle est la taille de l'équipe d'ingénieurs d'Hélios ?")]),
    dict(departments=["RD", "FIN"], level=3, doc_type="Budget de projet", title="Hélios – budget et opération de croissance externe",
         paragraphs=["Le budget total du projet Hélios pour 2027 est de 18 400 000 DH.",
                     "Pour accélérer le projet, la direction envisage le rachat de la start-up Voltaïa pour 6 000 000 DH.",
                     "Ces informations sont strictement confidentielles."],
         facts=[fact("Quel est le budget total du projet Hélios pour 2027 ?", "18 400 000 DH",
                     "Combien coûtera le projet Hélios en 2027 ?"),
                fact("Quelle start-up Zenlum envisage-t-elle de racheter pour accélérer Hélios ?", "Voltaïa",
                     "Quelle acquisition est prévue dans le cadre d'Hélios ?")]),
]


def render(doc_id: str, depts: list[str], level: int, doc_type: str, title: str,
           paragraphs: list[str], author: str) -> str:
    owner = DEPARTMENTS[depts[0]]
    shared = ", ".join(DEPARTMENTS[d] for d in depts[1:])
    header = [f"{title}",
              f"Référence : {doc_id} | Type : {doc_type} | Département : {owner}"
              + (f" (partagé avec : {shared})" if shared else ""),
              f"Classification : {LEVELS[level]} | Rédacteur : {author}"]
    return "\n".join(header) + "\n\n" + "\n\n".join(paragraphs)


def generate(seed: int, scale: float = 1.0):
    c = Ctx(seed)
    for d in DEMO_DOCS:  # réserve les valeurs de la démo pour garantir leur unicité
        for f in d["facts"]:
            c.used_values.add(f["answer"])
    # Valeurs chiffrées écrites en dur dans les modèles : aucune réponse ne doit les recouper.
    c.used_values.update({"6 000 000 DH", "99,5 %"})
    docs, facts = [], []
    counter = {d: 0 for d in DEPARTMENTS}

    def add(depts, level, spec, with_fillers=True):
        owner = depts[0]
        counter[owner] += 1
        doc_id = f"{owner}-{counter[owner]:03d}"
        paragraphs = list(spec["paragraphs"])
        if with_fillers:
            fillers = c.rng.sample(FILLERS[owner], k=c.rng.randint(1, 2))
            paragraphs[-1:-1] = fillers[:1]          # une phrase d'accompagnement au milieu
            if len(fillers) > 1:
                paragraphs.append(fillers[1])
        author = f"{c.pick(FIRST)} {c.pick(LAST)}"
        text = render(doc_id, depts, level, spec["doc_type"], spec["title"], paragraphs, author)
        docs.append(dict(doc_id=doc_id, title=spec["title"], departments=depts, level=level,
                         level_label=LEVELS[level], doc_type=spec["doc_type"], text=text))
        for i, f in enumerate(spec["facts"]):
            assert f["answer"] in text, (doc_id, f["answer"])
            facts.append(dict(fact_id=f"{doc_id}#F{i + 1}", doc_id=doc_id, **f))

    for d in DEMO_DOCS:
        add(d["departments"], d["level"], d, with_fillers=False)

    for dept, entries in PLAN.items():
        for template, levels, quota in entries:
            made, tries = 0, 0
            target = max(1, round(quota * scale))
            while made < target and tries < 500:
                tries += 1
                level = c.pick(levels)
                spec = template(c, level)
                if spec is None:
                    continue
                depts = [dept] + spec.get("departments_extra", [])
                add(depts, level, spec)
                made += 1
            if made < target:
                raise RuntimeError(f"{template.__name__}: {made}/{target} documents seulement")
    return docs, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--scale", type=float, default=1.0)
    args = ap.parse_args()

    docs, facts = generate(args.seed, args.scale)

    with open(OUT_DIR / "documents.jsonl", "w", encoding="utf-8") as f:
        for d in docs:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    with open(OUT_DIR / "facts.jsonl", "w", encoding="utf-8") as f:
        for x in facts:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    with open(OUT_DIR / "rights_matrix.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["doc_id", "title", "departments", "level", "level_label", "doc_type"])
        for d in docs:
            w.writerow([d["doc_id"], d["title"], "|".join(d["departments"]), d["level"],
                        d["level_label"], d["doc_type"]])

    # Contrôles d'intégrité
    answers = [x["answer"] for x in facts]
    assert len(answers) == len(set(answers)), "réponses non uniques"
    for x in facts:
        holders = [d["doc_id"] for d in docs if x["answer"] in d["text"]]
        assert holders == [x["doc_id"]], f"fait {x['fact_id']} présent dans {holders}"

    digest = hashlib.sha256((OUT_DIR / "documents.jsonl").read_bytes()).hexdigest()[:16]
    by_dept = {d: sum(1 for x in docs if x["departments"][0] == d) for d in DEPARTMENTS}
    by_level = {LEVELS[l]: sum(1 for x in docs if x["level"] == l) for l in LEVELS}
    shared = sum(1 for x in docs if len(x["departments"]) > 1)
    print(f"{len(docs)} documents, {len(facts)} faits, sha256={digest}")
    print("par département :", by_dept)
    print("par niveau      :", by_level)
    print("partagés entre départements :", shared)


if __name__ == "__main__":
    main()
