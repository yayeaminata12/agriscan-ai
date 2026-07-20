import os
import shutil
import zipfile
import tempfile
from datetime import datetime

from flask import Flask, render_template, redirect, url_for, request, flash, abort, send_file
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, UserMixin, login_user, login_required,
    logout_user, current_user
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

from utils.model_utils import predict_disease, RECOMMENDATIONS

DISEASE_CHOICES = list(RECOMMENDATIONS.keys())

# ----------------------------------------------------------------------------
# Configuration
# ----------------------------------------------------------------------------
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}

app = Flask(__name__)
app.config['SECRET_KEY'] = 'change-moi-en-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(BASE_DIR, 'database', 'agriscan.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 8 * 1024 * 1024  # 8 Mo max par image

db = SQLAlchemy(app)

login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = "Merci de te connecter pour accéder à cette page."
login_manager.login_message_category = "warning"


# ----------------------------------------------------------------------------
# Modèles de base de données
# ----------------------------------------------------------------------------
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    analyses = db.relationship('Analysis', backref='user', lazy=True, cascade='all, delete-orphan')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Analysis(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    filename = db.Column(db.String(255), nullable=False)
    disease = db.Column(db.String(120), nullable=False)
    confidence = db.Column(db.Float, nullable=False)
    recommendation = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Feedback utilisateur (pour amélioration future du modèle)
    is_accurate = db.Column(db.Boolean, nullable=True)   # None = pas encore de feedback
    corrected_disease = db.Column(db.String(120), nullable=True)  # renseigné si is_accurate=False

    # Avertissement généré au moment de l'analyse (confiance basse / image suspecte)
    warning = db.Column(db.String(255), nullable=True)


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# ----------------------------------------------------------------------------
# Fonctions utilitaires
# ----------------------------------------------------------------------------
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


# ----------------------------------------------------------------------------
# Routes - Authentification
# ----------------------------------------------------------------------------
@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm = request.form.get('confirm', '')

        if not username or not email or not password:
            flash("Tous les champs sont obligatoires.", "danger")
            return redirect(url_for('register'))

        if password != confirm:
            flash("Les mots de passe ne correspondent pas.", "danger")
            return redirect(url_for('register'))

        if User.query.filter_by(username=username).first():
            flash("Ce nom d'utilisateur est déjà pris.", "danger")
            return redirect(url_for('register'))

        if User.query.filter_by(email=email).first():
            flash("Cet email est déjà utilisé.", "danger")
            return redirect(url_for('register'))

        user = User(username=username, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        flash("Compte créé avec succès. Tu peux te connecter.", "success")
        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        user = User.query.filter_by(username=username).first()

        if user and user.check_password(password):
            login_user(user)
            next_page = request.args.get('next')
            return redirect(next_page or url_for('dashboard'))

        flash("Nom d'utilisateur ou mot de passe incorrect.", "danger")
        return redirect(url_for('login'))

    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash("Tu as été déconnecté.", "info")
    return redirect(url_for('login'))


# ----------------------------------------------------------------------------
# Routes - Application principale
# ----------------------------------------------------------------------------
@app.route('/dashboard')
@login_required
def dashboard():
    recent = (Analysis.query
              .filter_by(user_id=current_user.id)
              .order_by(Analysis.created_at.desc())
              .limit(5)
              .all())
    total = Analysis.query.filter_by(user_id=current_user.id).count()
    return render_template('dashboard.html', recent=recent, total=total)


@app.route('/upload', methods=['GET', 'POST'])
@login_required
def upload():
    if request.method == 'POST':
        if 'image' not in request.files:
            flash("Aucune image sélectionnée.", "danger")
            return redirect(url_for('upload'))

        file = request.files['image']

        if file.filename == '':
            flash("Aucune image sélectionnée.", "danger")
            return redirect(url_for('upload'))

        if not allowed_file(file.filename):
            flash("Format non supporté. Utilise une image PNG ou JPG.", "danger")
            return redirect(url_for('upload'))

        filename = secure_filename(file.filename)
        timestamp = datetime.utcnow().strftime('%Y%m%d%H%M%S')
        unique_filename = f"{current_user.id}_{timestamp}_{filename}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
        file.save(filepath)

        # Analyse IA
        result_data = predict_disease(filepath)
        disease = result_data["disease"]
        confidence = result_data["confidence"]
        recommendation = RECOMMENDATIONS.get(disease, "Aucune recommandation disponible.")

        # Message d'avertissement selon la qualité du résultat
        warning = None
        if not result_data["is_leaf_like"]:
            warning = (
                "Cette image ne ressemble pas à une feuille de pomme de terre. "
                "Le résultat ci-dessous n'est probablement pas fiable — réessaie avec "
                "une photo nette de la feuille, bien centrée."
            )
        elif result_data["is_low_confidence"]:
            warning = (
                "Résultat incertain : reprends la photo avec un meilleur éclairage "
                "et assure-toi que la feuille occupe bien le cadre."
            )

        analysis = Analysis(
            user_id=current_user.id,
            filename=unique_filename,
            disease=disease,
            confidence=confidence,
            recommendation=recommendation,
            warning=warning
        )
        db.session.add(analysis)
        db.session.commit()

        return redirect(url_for('result', analysis_id=analysis.id))

    return render_template('upload.html')


@app.route('/result/<int:analysis_id>')
@login_required
def result(analysis_id):
    analysis = Analysis.query.get_or_404(analysis_id)
    if analysis.user_id != current_user.id:
        abort(403)
    return render_template('result.html', analysis=analysis)


@app.route('/history')
@login_required
def history():
    page = request.args.get('page', 1, type=int)
    per_page = 10

    pagination = (Analysis.query
                  .filter_by(user_id=current_user.id)
                  .order_by(Analysis.created_at.desc())
                  .paginate(page=page, per_page=per_page, error_out=False))

    return render_template('history.html', analyses=pagination.items, pagination=pagination)


@app.route('/analysis/<int:analysis_id>/delete', methods=['POST'])
@login_required
def delete_analysis(analysis_id):
    analysis = Analysis.query.get_or_404(analysis_id)
    if analysis.user_id != current_user.id:
        abort(403)

    # Supprime aussi le fichier image du disque
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], analysis.filename)
    if os.path.exists(filepath):
        os.remove(filepath)

    db.session.delete(analysis)
    db.session.commit()

    flash("Analyse supprimée.", "info")
    return redirect(request.referrer or url_for('history'))


@app.route('/analysis/<int:analysis_id>/feedback', methods=['POST'])
@login_required
def feedback(analysis_id):
    analysis = Analysis.query.get_or_404(analysis_id)
    if analysis.user_id != current_user.id:
        abort(403)

    verdict = request.form.get('verdict')  # 'accurate' ou 'inaccurate'

    if verdict == 'accurate':
        analysis.is_accurate = True
        analysis.corrected_disease = None
        flash("Merci pour ton retour ! Ça confirme que le modèle a bien vu.", "success")

    elif verdict == 'inaccurate':
        corrected = request.form.get('corrected_disease')
        if corrected not in DISEASE_CHOICES:
            flash("Merci de sélectionner la maladie correcte.", "danger")
            return redirect(url_for('result', analysis_id=analysis.id))
        analysis.is_accurate = False
        analysis.corrected_disease = corrected
        flash("Merci ! Cette correction sera utile pour améliorer le modèle.", "success")

    db.session.commit()
    return redirect(url_for('result', analysis_id=analysis.id))


@app.route('/export-feedback')
@login_required
def export_feedback():
    """
    Génère un zip d'images organisées par dossier de classe (la vraie classe,
    corrigée par l'utilisateur si besoin), prêt à être réinjecté dans un futur
    entraînement sur Colab.
    """
    corrected_analyses = (Analysis.query
                           .filter(Analysis.is_accurate.isnot(None))
                           .all())

    if not corrected_analyses:
        flash("Aucun feedback enregistré pour le moment.", "warning")
        return redirect(url_for('history'))

    with tempfile.TemporaryDirectory() as tmp_dir:
        for a in corrected_analyses:
            true_label = a.disease if a.is_accurate else a.corrected_disease
            class_dir = os.path.join(tmp_dir, true_label)
            os.makedirs(class_dir, exist_ok=True)

            src = os.path.join(app.config['UPLOAD_FOLDER'], a.filename)
            if os.path.exists(src):
                shutil.copy(src, os.path.join(class_dir, a.filename))

        zip_path = os.path.join(tempfile.gettempdir(), 'agriscan_feedback_export.zip')
        if os.path.exists(zip_path):
            os.remove(zip_path)

        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
            for root, _, files in os.walk(tmp_dir):
                for f in files:
                    full_path = os.path.join(root, f)
                    arcname = os.path.relpath(full_path, tmp_dir)
                    zf.write(full_path, arcname)

    return send_file(zip_path, as_attachment=True, download_name='agriscan_feedback_export.zip')


# ----------------------------------------------------------------------------
# Lancement
# ----------------------------------------------------------------------------
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
