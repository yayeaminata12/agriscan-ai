"""
Migration : ajoute les colonnes de feedback à la table Analysis existante,
sans perdre les données déjà enregistrées.

Utilisation :
    python migrate_add_feedback.py
"""

import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), 'database', 'agriscan.db')

if not os.path.exists(DB_PATH):
    print("Aucune base existante trouvée — rien à migrer (elle sera créée proprement au prochain lancement).")
else:
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("PRAGMA table_info(analysis)")
    columns = [row[1] for row in cursor.fetchall()]

    if 'is_accurate' not in columns:
        cursor.execute("ALTER TABLE analysis ADD COLUMN is_accurate BOOLEAN")
        print("Colonne 'is_accurate' ajoutée.")
    else:
        print("Colonne 'is_accurate' déjà présente.")

    if 'corrected_disease' not in columns:
        cursor.execute("ALTER TABLE analysis ADD COLUMN corrected_disease VARCHAR(120)")
        print("Colonne 'corrected_disease' ajoutée.")
    else:
        print("Colonne 'corrected_disease' déjà présente.")

    conn.commit()
    conn.close()
    print("Migration terminée avec succès.")
