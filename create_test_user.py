"""
Script pour créer un utilisateur de test directement en base,
sans passer par le formulaire d'inscription.

Utilisation :
    python create_test_user.py
"""

from app import app, db, User

with app.app_context():
    db.create_all()

    username = "demo"
    email = "demo@agriscan.ai"
    password = "demo1234"

    if User.query.filter_by(username=username).first():
        print(f"L'utilisateur '{username}' existe déjà.")
    else:
        user = User(username=username, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        print("Utilisateur de test créé avec succès !")
        print(f"  Nom d'utilisateur : {username}")
        print(f"  Mot de passe      : {password}")
