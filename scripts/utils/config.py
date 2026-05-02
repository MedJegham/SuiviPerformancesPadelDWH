from pathlib import Path

# Le fichier est dans scripts/utils/, donc on remonte de 2 niveaux pour atteindre la racine
PROJECT_ROOT = Path(__file__).parent.parent.parent
DATA_DIR = PROJECT_ROOT / 'data'

# Sous-dossiers de données
DATA_SUBDIRS = {
    'tunisian': DATA_DIR / 'tunisian',
    'output': DATA_DIR / 'output'
}

# Créer les dossiers nécessaires
for subdir in DATA_SUBDIRS.values():
    subdir.mkdir(parents=True, exist_ok=True)

# Configuration de la base de données
DB_CONFIG = {
    'host': 'localhost',
    'database': 'padel_dwh',
    'user': 'postgres',
    'password': 'admin',  # Mot de passe par défaut pour pgAdmin
    'port': 5432
}

# Paramètres ETL
ETL_CONFIG = {
    'chunk_size': 1000,
    'encoding': 'utf-8',
    'date_format': '%Y-%m-%d',
    'datetime_format': '%Y-%m-%d %H:%M:%S'
}

# Fichiers de données
DATA_FILES = {
    'joueurs': DATA_SUBDIRS['tunisian'] / 'joueurs.csv',
    'matchs': DATA_SUBDIRS['tunisian'] / 'matchs.csv',
    'points': DATA_SUBDIRS['tunisian'] / 'points.csv',
    'tournois': DATA_SUBDIRS['tunisian'] / 'tournois.csv',
    'equipes': DATA_SUBDIRS['tunisian'] / 'equipes.csv',
    'clubs': DATA_SUBDIRS['tunisian'] / 'clubs.csv',
    'arbitres': DATA_SUBDIRS['tunisian'] / 'arbitres.csv',
    'entraineurs': DATA_SUBDIRS['tunisian'] / 'entraineurs.csv'
}

# Paramètres de visualisation
VISUALIZATION_CONFIG = {
    'style': 'seaborn-v0_8-darkgrid',
    'colors': ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd', '#8c564b'],
    'figure_size': (12, 8),
    'dpi': 100
}

# Logging configuration
LOG_CONFIG = {
    'level': 'INFO',
    'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    'file': PROJECT_ROOT / 'logs' / 'padel_dwh.log'
}

# Créer le dossier logs
(PROJECT_ROOT / 'logs').mkdir(exist_ok=True)