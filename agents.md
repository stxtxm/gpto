# AGEN.md – Guide de l’agent de développement

## 1. Vue d’ensemble
`gpto` est une application Python qui pilote Chrome via Selenium (ou un wrapper similaire) pour extraire des données depuis le Web. 
Le code est organisé sous le paquet `src/` et est empaqueté dans un conteneur Docker pour garantir la même version de Chrome et des dépendances.

## 2. Installation

### 2.1 Environnement local
```bash
# Crée un venv
python3 -m venv .venv
source .venv/bin/activate

# Installe les dépendances
pip install -r requirements.txt
```

### 2.2 Docker
```bash
docker compose build          # construit l’image
docker compose up --detach    # lance le conteneur en arrière‑plan
```
Le conteneur exécute `start.sh`, qui lance `python -m src.main`.

## 3. Utilisation

- **Lancement direct** (local) :
```bash
python -m src.main
```
- **Via Docker** :
```bash
docker compose up
```
Les paramètres de configuration sont gérés dans `src/config.py` (variables d’environnement : `CHROME_BIN`, `SCRAPER_TIMEOUT`, …).

## 4. Structure du code

| Module            | Fonction principale |
|-------------------|----------------------|
| `api.py`          | Interface API exposée (si le projet doit être appelé à distance) |
| `browser.py`      | Gestion du driver Chrome, options de profil, fermeture propre |
| `config.py`       | Chargement centralisé de la configuration (dotenv, defaults) |
| `scraper.py`      | Récupération et parsing du contenu Web |
| `main.py`         | Coordination : initialise le navigateur → exécute le scraper → nettoie |
| `__init__.py`     | Permet `import src` |

## 5. Débogage

- **Screenshots** sont dans `screenshots/` : `debug.png` (état du navigateur), `login_failed.png` (échec d’authentification).  
- **Logs** : le script écrit sur `stdout`. En Docker, consulter avec :
```bash
docker compose logs -f
```

## 6. Bonnes pratiques

1. **Modularité** – chaque nouvelle fonctionnalité doit se placer dans un nouveau module (ex. `src/feature_x.py`) et être importée depuis `main.py`.
2. **Tests** – ajoutez des tests unitaires dans un futur répertoire `tests/` (ex. `pytest`).  
3. **Gestion du profil Chrome** – évitez de commiter le répertoire `chrome_profile/`. 
4. **Docker** – mettez à jour le `Dockerfile` uniquement si vous changez la version de Chrome ou ajoutez des paquets système.

---
*Ce fichier servira d’aide rapide à tout développeur (ou agent IA) qui doit prendre en main le projet, installer les dépendances, exécuter le code et étendre les fonctionnalités.*