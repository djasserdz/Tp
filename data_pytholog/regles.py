# -*- coding: utf-8 -*-
"""
Règles COMMUNES aux trois approches (format pytholog).
Chaque approche (classique, défauts, flou) les réutilise à sa manière :
  - classique : conditions strictes d'une recommandation
  - défauts   : prérequis P des règles par défaut
  - flou      : porte d'accès (acces_ok) et choix des variables d'entrée
"""

REGLES = [
    # ---- Condition d'accès (commune)
    "acces_ok(E) :- moyenne_suffisante(E), l2_validee(E)",

    # ---- Compétences déduites des niveaux (communes)
    "competence(E, ia)    :- niveau(E, maths, bon),     niveau(E, algo, bon)",
    "competence(E, ia)    :- niveau(E, maths, bon),     niveau(E, algo, moyen)",
    "competence(E, ia)    :- niveau(E, maths, moyen),   niveau(E, algo, bon)",
    "competence(E, gl)    :- niveau(E, prog, bon),      niveau(E, algo, bon)",
    "competence(E, gl)    :- niveau(E, prog, bon),      niveau(E, algo, moyen)",
    "competence(E, gl)    :- niveau(E, prog, moyen),    niveau(E, algo, bon)",
    "competence(E, cyber) :- niveau(E, reseaux, bon),   niveau(E, prog, moyen)",
    "competence(E, cyber) :- niveau(E, reseaux, bon),   niveau(E, prog, bon)",
    "competence(E, cyber) :- niveau(E, reseaux, moyen), niveau(E, prog, bon)",

    # ---- Non-admissibilité (commune)
    "non_admissible(E, S) :- etudiant(E), specialite(S), moyenne_insuffisante(E)",
    "non_admissible(E, S) :- etudiant(E), specialite(S), l2_non_validee(E)",
    "non_admissible(E, S) :- etudiant(E), specialite(S), refus(E, S)",
]