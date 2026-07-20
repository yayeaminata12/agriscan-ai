"""
Migration : ajoute la colonne 'warning' à la table Analysis existante,
sans perdre les données déjà enregistrées.

Utilisation :
    python migrate_add_warning.py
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

    if 'warning' not in columns:
        cursor.execute("ALTER TABLE analysis ADD COLUMN warning VARCHAR(255)")
        print("Colonne 'warning' ajoutée.")
    else:
        print("Colonne 'warning' déjà présente.")

    conn.commit()
    conn.close()
    print("Migration terminée avec succès.")
