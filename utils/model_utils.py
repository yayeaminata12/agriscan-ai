import os
import json
import random
import colorsys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
MODEL_PATH_KERAS = os.path.join(BASE_DIR, 'model', 'potato_disease_model.keras')
MODEL_PATH_H5 = os.path.join(BASE_DIR, 'model', 'potato_disease_model.h5')
LABELS_PATH = os.path.join(BASE_DIR, 'model', 'labels.json')
IMG_SIZE = (224, 224)

LOW_CONFIDENCE_THRESHOLD = 60  # en %

# Recommandations affichées à l'utilisateur selon la maladie détectée
RECOMMENDATIONS = {
    "Potato___healthy": (
        "La feuille semble saine. Continue une surveillance régulière et "
        "maintiens un arrosage adapté sans excès d'humidité sur le feuillage."
    ),
    "Potato___Early_blight": (
        "Mildiou précoce (Alternaria solani) détecté. Retire les feuilles atteintes, "
        "améliore l'aération entre les plants et envisage un traitement fongicide adapté."
    ),
    "Potato___Late_blight": (
        "Mildiou tardif (Phytophthora infestans) détecté — maladie agressive. "
        "Élimine rapidement les plants touchés, évite l'arrosage par aspersion "
        "et applique un traitement fongicide en urgence pour limiter la propagation."
    ),
}

_model = None
_labels = None
_model_load_attempted = False


def _load_model():
    """Charge le modèle et les labels une seule fois (lazy loading)."""
    global _model, _labels, _model_load_attempted

    if _model_load_attempted:
        return

    _model_load_attempted = True

    if os.path.exists(LABELS_PATH):
        with open(LABELS_PATH, 'r', encoding='utf-8') as f:
            _labels = json.load(f)

    model_path = MODEL_PATH_KERAS if os.path.exists(MODEL_PATH_KERAS) else MODEL_PATH_H5

    if os.path.exists(model_path):
        try:
            import tensorflow as tf
            _model = tf.keras.models.load_model(model_path, compile=False, safe_mode=False)
            print(f"[AgriScan AI] Modèle chargé avec succès depuis {os.path.basename(model_path)}.")
        except Exception as e:
            print(f"[AgriScan AI] Erreur lors du chargement du modèle : {e}")
            _model = None
    else:
        print(
            "[AgriScan AI] ATTENTION : aucun modèle trouvé dans model/ "
            "(potato_disease_model.keras ou .h5).\n"
            "Place le fichier exporté depuis le notebook Colab dans le dossier model/.\n"
            "En attendant, l'application utilise des prédictions factices pour permettre "
            "de tester le reste de l'appli."
        )


def _looks_like_leaf(image_path, min_ratio=0.12):
    """
    Heuristique simple (pas de modèle dédié) : une feuille est en général dominée par
    des teintes vert/jaune/brun avec une saturation minimale. On calcule la proportion
    de pixels dans cette gamme de teintes ; si elle est trop faible, l'image ne
    ressemble probablement pas à une feuille (ex: photo d'un objet, d'un visage...).
    Retourne (is_leaf_like: bool, ratio: float).
    """
    try:
        from PIL import Image
        img = Image.open(image_path).convert('RGB').resize((80, 80))
        pixels = list(img.getdata())

        plant_like = 0
        for r, g, b in pixels:
            h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            hue_deg = h * 360
            # gamme vert/jaune/brun (feuilles saines ou malades), avec assez de saturation/luminosité
            if 20 <= hue_deg <= 170 and s > 0.15 and v > 0.15:
                plant_like += 1

        ratio = plant_like / len(pixels)
        return ratio >= min_ratio, round(ratio, 3)
    except Exception as e:
        print(f"[AgriScan AI] Erreur analyse couleur : {e}")
        return True, None  # en cas d'erreur, on ne bloque pas l'utilisateur


def predict_disease(image_path):
    """
    Prend le chemin d'une image et retourne un dict :
        {
            "disease": str,
            "confidence": float,       # en %
            "is_low_confidence": bool, # confiance < LOW_CONFIDENCE_THRESHOLD
            "is_leaf_like": bool,      # l'image ressemble-t-elle à une feuille ?
        }
    Si le modèle réel n'est pas disponible, retourne une prédiction factice
    (utile pour développer/tester l'UI sans attendre l'entraînement).
    """
    _load_model()

    is_leaf_like, _ = _looks_like_leaf(image_path)

    if _model is not None and _labels is not None:
        import numpy as np
        import tensorflow as tf

        img = tf.keras.utils.load_img(image_path, target_size=IMG_SIZE)
        arr = tf.keras.utils.img_to_array(img)
        arr = np.expand_dims(arr, axis=0)

        preds = _model.predict(arr, verbose=0)[0]
        class_id = int(np.argmax(preds))
        confidence = round(float(np.max(preds)) * 100, 2)
        disease = _labels[str(class_id)]
    else:
        # --- Mode démo (pas de modèle chargé) ---
        fake_classes = ["Potato___healthy", "Potato___Early_blight", "Potato___Late_blight"]
        disease = random.choice(fake_classes)
        confidence = round(random.uniform(70, 99), 2)

    return {
        "disease": disease,
        "confidence": confidence,
        "is_low_confidence": confidence < LOW_CONFIDENCE_THRESHOLD,
        "is_leaf_like": is_leaf_like,
    }
