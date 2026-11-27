# -*- coding: utf-8 -*-
"""
Faits pytholog dérivés de etudiants.py (écrits littéralement).
niveau : faible (<11) / moyen (11-13.9) / bon (>=14)
interet(E, S) : score d'intérêt >= 6/10 ; absences_elevees : >= 8 absences
"""

FAITS = [
    "specialite(ia)", "specialite(gl)", "specialite(cyber)",
    # e1 - Amina
    'etudiant(e1)', 'niveau(e1, moyenne, bon)', 'moyenne_suffisante(e1)', 'l2_validee(e1)', 'niveau(e1, maths, bon)', 'niveau(e1, prog, bon)', 'niveau(e1, reseaux, moyen)', 'niveau(e1, algo, bon)', 'interet(e1, ia)',
    # e2 - Karim
    'etudiant(e2)', 'niveau(e2, moyenne, bon)', 'moyenne_suffisante(e2)', 'l2_validee(e2)', 'niveau(e2, maths, faible)', 'niveau(e2, prog, bon)', 'niveau(e2, reseaux, moyen)', 'niveau(e2, algo, bon)', 'interet(e2, gl)',
    # e3 - Sara
    'etudiant(e3)', 'niveau(e3, moyenne, bon)', 'moyenne_suffisante(e3)', 'l2_validee(e3)', 'niveau(e3, maths, moyen)', 'niveau(e3, prog, moyen)', 'niveau(e3, reseaux, bon)', 'niveau(e3, algo, moyen)', 'interet(e3, cyber)', 'habilitation_refusee(e3)',
    # e4 - Yacine
    'etudiant(e4)', 'niveau(e4, moyenne, moyen)', 'moyenne_insuffisante(e4)', 'l2_validee(e4)', 'niveau(e4, maths, bon)', 'niveau(e4, prog, moyen)', 'niveau(e4, reseaux, moyen)', 'niveau(e4, algo, moyen)', 'interet(e4, ia)', 'interet(e4, gl)', 'interet(e4, cyber)',
    # e5 - Lina
    'etudiant(e5)', 'niveau(e5, moyenne, moyen)', 'moyenne_suffisante(e5)', 'l2_validee(e5)', 'niveau(e5, maths, bon)', 'niveau(e5, prog, faible)', 'niveau(e5, reseaux, faible)', 'niveau(e5, algo, moyen)', 'interet(e5, ia)',
    # e6 - Walid
    'etudiant(e6)', 'niveau(e6, moyenne, moyen)', 'moyenne_suffisante(e6)', 'l2_non_validee(e6)', 'niveau(e6, maths, moyen)', 'niveau(e6, prog, bon)', 'niveau(e6, reseaux, bon)', 'niveau(e6, algo, moyen)', 'interet(e6, gl)', 'interet(e6, cyber)',
    # e7 - Nour
    'etudiant(e7)', 'niveau(e7, moyenne, bon)', 'moyenne_suffisante(e7)', 'l2_validee(e7)', 'niveau(e7, maths, bon)', 'niveau(e7, prog, bon)', 'niveau(e7, reseaux, bon)', 'niveau(e7, algo, bon)', 'interet(e7, ia)', 'interet(e7, gl)', 'interet(e7, cyber)', 'refus(e7, gl)',
    # e8 - Bilal
    'etudiant(e8)', 'niveau(e8, moyenne, moyen)', 'moyenne_suffisante(e8)', 'l2_validee(e8)', 'niveau(e8, maths, faible)', 'niveau(e8, prog, moyen)', 'niveau(e8, reseaux, bon)', 'niveau(e8, algo, faible)', 'interet(e8, cyber)', 'absences_elevees(e8)',
    # e9 - Meriem
    'etudiant(e9)', 'niveau(e9, moyenne, moyen)', 'moyenne_suffisante(e9)', 'l2_validee(e9)', 'niveau(e9, maths, moyen)', 'niveau(e9, prog, bon)', 'niveau(e9, reseaux, moyen)', 'niveau(e9, algo, faible)', 'interet(e9, gl)',
    # e10 - Ilyes
    'etudiant(e10)', 'niveau(e10, moyenne, faible)', 'moyenne_insuffisante(e10)', 'l2_validee(e10)', 'niveau(e10, maths, faible)', 'niveau(e10, prog, faible)', 'niveau(e10, reseaux, faible)', 'niveau(e10, algo, faible)',
    # e11 - Rania
    'etudiant(e11)', 'niveau(e11, moyenne, bon)', 'moyenne_suffisante(e11)', 'l2_validee(e11)', 'niveau(e11, maths, bon)', 'niveau(e11, prog, bon)', 'niveau(e11, reseaux, bon)', 'niveau(e11, algo, bon)', 'interet(e11, ia)', 'interet(e11, gl)', 'interet(e11, cyber)', 'absences_elevees(e11)',
    # e12 - Anis
    'etudiant(e12)', 'niveau(e12, moyenne, bon)', 'moyenne_suffisante(e12)', 'l2_validee(e12)', 'niveau(e12, maths, bon)', 'niveau(e12, prog, moyen)', 'niveau(e12, reseaux, bon)', 'niveau(e12, algo, moyen)', 'interet(e12, cyber)',
]
