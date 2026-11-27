
"""Données brutes : spécialités et profils d'étudiants (notes /20, intérêts /10)."""

SPECIALITES = {
    "ia": "Intelligence artificielle",
    "gl": "Génie logiciel",
    "cyber": "Cybersécurité",
}

# ------------------------------------------------------------------
# 2. Base de données des étudiants (notes /20, intérêts /10)
# ------------------------------------------------------------------
ETUDIANTS = {
    "e1": dict(nom="Amina", moyenne=16.0, l2=True, maths=17, prog=15, reseaux=11, algo=16,
            interet={'ia': 9, 'gl': 5, 'cyber': 3}, absences=1, habil_refusee=False, refus=[]),
    "e2": dict(nom="Karim", moyenne=14.5, l2=True, maths=10, prog=17, reseaux=12, algo=15,
            interet={'ia': 3, 'gl': 9, 'cyber': 4}, absences=2, habil_refusee=False, refus=[]),
    "e3": dict(nom="Sara", moyenne=15.0, l2=True, maths=11, prog=13, reseaux=17, algo=12,
            interet={'ia': 2, 'gl': 4, 'cyber': 9}, absences=0, habil_refusee=True, refus=[]),
    "e4": dict(nom="Yacine", moyenne=11.0, l2=True, maths=14, prog=12, reseaux=13, algo=12,
            interet={'ia': 7, 'gl': 6, 'cyber': 6}, absences=3, habil_refusee=False, refus=[]),
    "e5": dict(nom="Lina", moyenne=13.0, l2=True, maths=15, prog=8, reseaux=10, algo=13,
            interet={'ia': 8, 'gl': 3, 'cyber': 2}, absences=2, habil_refusee=False, refus=[]),
    "e6": dict(nom="Walid", moyenne=12.5, l2=False, maths=13, prog=14, reseaux=14, algo=13,
            interet={'ia': 5, 'gl': 7, 'cyber': 7}, absences=1, habil_refusee=False, refus=[]),
    "e7": dict(nom="Nour", moyenne=17.0, l2=True, maths=16, prog=16, reseaux=16, algo=17,
            interet={'ia': 6, 'gl': 7, 'cyber': 8}, absences=0, habil_refusee=False, refus=['gl']),
    "e8": dict(nom="Bilal", moyenne=12.0, l2=True, maths=9, prog=11, reseaux=15, algo=9,
            interet={'ia': 1, 'gl': 2, 'cyber': 8}, absences=9, habil_refusee=False, refus=[]),
    "e9": dict(nom="Meriem", moyenne=13.5, l2=True, maths=12, prog=14, reseaux=12, algo=9,
            interet={'ia': 4, 'gl': 8, 'cyber': 5}, absences=1, habil_refusee=False, refus=[]),
    "e10": dict(nom="Ilyes", moyenne=10.0, l2=True, maths=8, prog=9, reseaux=9, algo=8,
            interet={'ia': 3, 'gl': 3, 'cyber': 3}, absences=4, habil_refusee=False, refus=[]),
    "e11": dict(nom="Rania", moyenne=15.5, l2=True, maths=15, prog=15, reseaux=14, algo=14,
            interet={'ia': 8, 'gl': 8, 'cyber': 7}, absences=10, habil_refusee=False, refus=[]),
    "e12": dict(nom="Anis", moyenne=14.0, l2=True, maths=14, prog=13, reseaux=15, algo=11,
            interet={'ia': 5, 'gl': 5, 'cyber': 9}, absences=2, habil_refusee=False, refus=[]),
}
