"""
Script de nettoyage de données pour le projet Padel Data Warehouse

Ce script nettoie et standardise les données des joueurs, matchs, tournois et points.
"""
import sys
from pathlib import Path

# Ajouter le dossier parent au chemin Python pour pouvoir importer les modules
# Si on est appelé depuis main.py, le path est déjà configuré
# Sinon, on ajoute scripts/ au path
scripts_dir = Path(__file__).parent.parent
if str(scripts_dir) not in sys.path:
    sys.path.insert(0, str(scripts_dir))

import pandas as pd
import numpy as np
import re
from datetime import datetime
import logging

# Essayer d'abord avec scripts.utils, puis avec utils
try:
    from scripts.utils.config import DATA_FILES, DATA_SUBDIRS
    from scripts.utils.helpers import DataValidator, DataTransformer, FileHandler
except ImportError:
    from utils.config import DATA_FILES, DATA_SUBDIRS
    from utils.helpers import DataValidator, DataTransformer, FileHandler

# Configuration du logging (pour enregistrer les messages)
logger = logging.getLogger(__name__)


class DataCleaner:
    """
    Classe principale pour nettoyer les données du padel.
    
    Cette classe contient des méthodes simples pour nettoyer chaque type de données.
    """

    def __init__(self):
        """Initialise les outils de validation, transformation et gestion de fichiers"""
        self.validator = DataValidator()
        self.transformer = DataTransformer()
        self.file_handler = FileHandler()

    def clean_players_data(self, df):
        """
        Nettoie les données des joueurs.
        
        Étapes de nettoyage:
        1. Standardise les noms (enlève les espaces, met en majuscules)
        2. Valide les emails
        3. Valide les numéros de téléphone
        4. Standardise la main dominante (Droite/Gauche)
        5. Valide les âges (doit être entre 16 et 60 ans)
        6. Valide l'expérience (doit être positive)
        7. Valide le classement (doit être entre 1000 et 2000)
        8. Standardise les noms de villes
        9. Génère un ID unique pour chaque joueur
        """
        logger.info("Début du nettoyage des données joueurs...")

        # Vérifier si le DataFrame est vide
        if df.empty:
            logger.warning("Aucune donnée de joueurs à nettoyer")
            return df

        # Créer une copie pour ne pas modifier les données originales
        df_clean = df.copy()

        # ÉTAPE 1: Nettoyer les noms et prénoms
        # .strip() enlève les espaces au début et à la fin
        # .title() met la première lettre en majuscule
        df_clean['nom'] = df_clean['nom'].str.strip().str.title()
        df_clean['prenom'] = df_clean['prenom'].str.strip().str.title()

        # ÉTAPE 2: Valider les emails (vérifie le format)
        df_clean['email'] = df_clean['email'].apply(self.validator.validate_email)

        # ÉTAPE 3: Valider les numéros de téléphone (formate en +216 XX XXX XXX)
        df_clean['telephone'] = df_clean['telephone'].apply(self.validator.validate_phone)

        # ÉTAPE 4: Standardiser la main dominante
        # Enlève les espaces et met en majuscule
        df_clean['main_dominante'] = df_clean['main_dominante'].str.strip().str.title()
        
        # Convertit toutes les variations en "Droite" ou "Gauche"
        def standardize_hand(hand):
            if pd.isna(hand) or hand == '':
                return 'Droite'  # Par défaut
            hand_lower = str(hand).lower()
            if 'droit' in hand_lower:
                return 'Droite'
            else:
                return 'Gauche'
        
        df_clean['main_dominante'] = df_clean['main_dominante'].apply(standardize_hand)

        # ÉTAPE 5: Valider les âges
        # Convertit en nombre, et si ce n'est pas possible, met NaN
        df_clean['age'] = pd.to_numeric(df_clean['age'], errors='coerce')
        # Garde seulement les âges entre 16 et 60 ans
        df_clean['age'] = df_clean['age'].apply(lambda x: x if 16 <= x <= 60 else np.nan)

        # ÉTAPE 6: Valider l'expérience (en années)
        df_clean['experience_ans'] = pd.to_numeric(df_clean['experience_ans'], errors='coerce')
        # S'assure que l'expérience est positive (minimum 0)
        df_clean['experience_ans'] = df_clean['experience_ans'].apply(
            lambda x: max(0, x) if not pd.isna(x) else 0
        )

        # ÉTAPE 7: Valider le classement
        df_clean['classement'] = pd.to_numeric(df_clean['classement'], errors='coerce')
        # Le classement doit être entre 1000 et 2000, sinon on met 1500 (moyenne)
        df_clean['classement'] = df_clean['classement'].apply(
            lambda x: x if 1000 <= x <= 2000 else 1500
        )

        # ÉTAPE 8: Standardiser les noms de villes
        df_clean['ville'] = df_clean['ville'].str.strip().str.title()

        # ÉTAPE 9: Générer un ID unique pour chaque joueur
        # Utilise le nom, prénom et téléphone pour créer un ID unique
        df_clean['joueur_uid'] = df_clean.apply(
            lambda row: self.validator.generate_hash_id(
                row['nom'], 
                row['prenom'], 
                row['telephone']
            ),
            axis=1
        )

        logger.info(f"Nettoyage terminé: {len(df_clean)} joueurs nettoyés")
        return df_clean

    def clean_matches_data(self, df, players_df):
        """
        Nettoie les données des matchs.
        
        Étapes de nettoyage:
        1. Valide et formate les dates
        2. Valide les heures (format HH:MM)
        3. Valide les scores (format 6-4 6-3)
        4. Valide les durées (entre 15 et 180 minutes)
        5. Vérifie que les équipes existent
        6. Vérifie que le gagnant correspond au score
        7. Calcule la différence de sets
        8. Catégorise l'intensité du match
        9. Génère un ID unique pour chaque match
        """
        logger.info("Début du nettoyage des données matchs...")

        if df.empty:
            logger.warning("Aucune donnée de matchs à nettoyer")
            return df

        df_clean = df.copy()

        # ÉTAPE 1: Valider les dates
        if 'date' in df_clean.columns:
            df_clean['date'] = df_clean['date'].apply(self.validator.validate_date)
        else:
            logger.warning("Colonne 'date' manquante")
            df_clean['date'] = None

        # ÉTAPE 2: Valider les heures (format HH:MM)
        if 'heure' in df_clean.columns:
            df_clean['heure'] = df_clean['heure'].astype(str).str.strip()
            # Vérifie que l'heure est au format HH:MM
            def validate_time(time_str):
                if re.match(r'^\d{1,2}:\d{2}$', str(time_str)):
                    return time_str
                else:
                    return '00:00'  # Valeur par défaut
            
            df_clean['heure'] = df_clean['heure'].apply(validate_time)
        else:
            df_clean['heure'] = '00:00'
            logger.warning("Colonne 'heure' manquante")

        # ÉTAPE 3: Valider les scores
        if 'score' in df_clean.columns:
            # Le score peut être dans 'score' ou 'score_equipe1' et 'score_equipe2'
            if 'score_equipe1' in df_clean.columns and 'score_equipe2' in df_clean.columns:
                # Combiner les scores
                df_clean['score'] = df_clean['score_equipe1'].astype(str) + ' ' + df_clean['score_equipe2'].astype(str)
            
            df_clean['score_info'] = df_clean['score'].apply(self.validator.validate_score)
        else:
            logger.warning("Colonne 'score' manquante")
            df_clean['score'] = ''
            df_clean['score_info'] = df_clean['score'].apply(self.validator.validate_score)

        # Extraire les informations du score
        df_clean['score_valid'] = df_clean['score_info'].apply(lambda x: x.get('valid', False))
        df_clean['sets_joueur1'] = df_clean['score_info'].apply(lambda x: x.get('games_player1', 0))
        df_clean['sets_joueur2'] = df_clean['score_info'].apply(lambda x: x.get('games_player2', 0))
        df_clean['total_sets'] = df_clean['score_info'].apply(lambda x: x.get('total_sets', 0))

        # ÉTAPE 4: Valider les durées (en minutes)
        df_clean['duree_min'] = pd.to_numeric(df_clean['duree_min'], errors='coerce')
        # Une durée normale est entre 15 et 180 minutes
        df_clean['duree_min'] = df_clean['duree_min'].apply(
            lambda x: x if 15 <= x <= 180 else 60  # 60 minutes par défaut
        )

        # ÉTAPE 5: Vérifier que les équipes existent (simplifié)
        # On garde les IDs d'équipes tels quels pour l'instant

        # ÉTAPE 6: Vérifier que le gagnant correspond au score
        def validate_winner(row):
            """Vérifie que le gagnant correspond bien au score"""
            if row['gagnant'] == 1:
                return row['sets_joueur1'] > row['sets_joueur2']
            elif row['gagnant'] == 2:
                return row['sets_joueur2'] > row['sets_joueur1']
            else:
                return False
        
        df_clean['gagnant_valide'] = df_clean.apply(validate_winner, axis=1)

        # ÉTAPE 7: Calculer la différence de sets
        df_clean['diff_sets'] = abs(df_clean['sets_joueur1'] - df_clean['sets_joueur2'])

        # ÉTAPE 8: Catégoriser l'intensité du match
        def categorize_intensity(diff):
            """Catégorise l'intensité selon la différence de sets"""
            if diff <= 1:
                return 'Équilibré'
            elif diff == 2:
                return 'Serré'
            else:
                return 'Dominant'
        
        df_clean['intensite'] = df_clean['diff_sets'].apply(categorize_intensity)

        # ÉTAPE 9: Générer un ID unique pour le match
        df_clean['match_uid'] = df_clean.apply(
            lambda row: self.validator.generate_hash_id(
                str(row['date']), 
                str(row.get('id_equipe1', '')), 
                str(row.get('id_equipe2', ''))
            ),
            axis=1
        )

        # Extraire des informations temporelles (année, mois, etc.)
        df_clean = self.transformer.extract_datetime_features(df_clean, 'date')

        logger.info(f"Nettoyage terminé: {len(df_clean)} matchs nettoyés")
        return df_clean

    def clean_tournaments_data(self, df):
        """
        Nettoie les données des tournois.
        
        Étapes de nettoyage:
        1. Standardise les noms de tournois
        2. Valide les dates de début et fin
        3. Vérifie que la date de fin est après la date de début
        4. Standardise les niveaux (Amateur, Semi-professionnel, Professionnel, International)
        5. Standardise les surfaces (Artificial Grass, Cement, Sand, etc.)
        6. Standardise les villes
        7. Extrait et valide les prix
        8. Calcule la durée du tournoi en jours
        9. Génère un ID unique
        """
        logger.info("Début du nettoyage des données tournois...")

        if df.empty:
            logger.warning("Aucune donnée de tournois à nettoyer")
            return df

        df_clean = df.copy()

        # ÉTAPE 1: Standardiser les noms
        if 'nom' in df_clean.columns:
            df_clean['nom'] = df_clean['nom'].str.strip()
        else:
            logger.warning("Colonne 'nom' manquante")
            df_clean['nom'] = 'Tournoi sans nom'

        # ÉTAPE 2: Valider les dates
        if 'date_debut' in df_clean.columns:
            df_clean['date_debut'] = df_clean['date_debut'].apply(self.validator.validate_date)
        else:
            logger.warning("Colonne 'date_debut' manquante")
            df_clean['date_debut'] = None
            
        if 'date_fin' in df_clean.columns:
            df_clean['date_fin'] = df_clean['date_fin'].apply(self.validator.validate_date)
        else:
            logger.warning("Colonne 'date_fin' manquante")
            df_clean['date_fin'] = None

        # ÉTAPE 3: Vérifier que les dates sont cohérentes
        def validate_dates(row):
            """Vérifie que la date de fin est après la date de début"""
            if pd.notna(row['date_debut']) and pd.notna(row['date_fin']):
                return row['date_debut'] <= row['date_fin']
            return False
        
        df_clean['dates_valides'] = df_clean.apply(validate_dates, axis=1)

        # ÉTAPE 4: Standardiser les niveaux
        if 'niveau' in df_clean.columns:
            df_clean['niveau'] = df_clean['niveau'].astype(str).str.lower().str.strip()
            
            # Mapping des niveaux vers des valeurs standardisées
            level_mapping = {
                'local': 'Amateur',
                'regional': 'Semi-professionnel',
                'régional': 'Semi-professionnel',
                'national': 'Professionnel',
                'international': 'International',
                'amateur': 'Amateur',
                'semi-professionnel': 'Semi-professionnel',
                'professionnel': 'Professionnel'
            }
            
            df_clean['niveau'] = df_clean['niveau'].map(level_mapping).fillna('Amateur')
        else:
            logger.warning("Colonne 'niveau' manquante")
            df_clean['niveau'] = 'Amateur'

        # ÉTAPE 5: Standardiser les surfaces
        if 'surface' in df_clean.columns:
            df_clean['surface'] = df_clean['surface'].str.strip()
            
            surface_mapping = {
                'artificial grass': 'Artificial Grass',
                'gazon artificiel': 'Artificial Grass',
                'ciment': 'Cement',
                'cement': 'Cement',
                'béton': 'Cement',
                'sable': 'Sand',
                'sand': 'Sand',
                'terre battue': 'Clay',
                'clay': 'Clay'
            }
            
            def map_surface(surface):
                if isinstance(surface, str):
                    return surface_mapping.get(surface.lower(), surface)
                return 'Artificial Grass'
            
            df_clean['surface'] = df_clean['surface'].apply(map_surface)
        else:
            logger.warning("Colonne 'surface' manquante")
            df_clean['surface'] = 'Artificial Grass'

        # ÉTAPE 6: Standardiser les villes
        if 'ville' in df_clean.columns:
            df_clean['ville'] = df_clean['ville'].str.strip().str.title()
        elif 'lieu' in df_clean.columns:
            df_clean['ville'] = df_clean['lieu'].str.strip().str.title()
        else:
            logger.warning("Colonnes 'ville' et 'lieu' manquantes")
            df_clean['ville'] = 'Inconnu'

        # ÉTAPE 7: Extraire et valider les prix
        prize_column = 'prix_premier' if 'prix_premier' in df_clean.columns else 'prize_premier'
        if prize_column not in df_clean.columns:
            logger.warning("Colonne de prix manquante")
            df_clean['prix_premier'] = 0
        
        def extract_prize(prize_str):
            """Extrait le montant numérique du prix"""
            if pd.isna(prize_str):
                return 0
            if isinstance(prize_str, (int, float)):
                return float(prize_str)
            # Extraire les chiffres
            numbers = re.findall(r'\d+', str(prize_str))
            return float(numbers[0]) if numbers else 0.0

        prize_col = 'prix_premier' if 'prix_premier' in df_clean.columns else 'prize_premier'
        df_clean['prize_numerique'] = df_clean[prize_col].apply(extract_prize)
        
        if 'prix_premier' in df_clean.columns and 'prize_premier' not in df_clean.columns:
            df_clean['prize_premier'] = df_clean['prize_numerique']

        # Catégoriser les prix
        def categorize_prize(prize):
            """Catégorise le prix selon le montant"""
            if prize == 0:
                return 'Gratuit'
            elif prize < 1000:
                return 'Petit prix'
            elif prize < 5000:
                return 'Prix moyen'
            elif prize < 20000:
                return 'Gros prix'
            else:
                return 'Prestigieux'
        
        df_clean['categorie_prix'] = df_clean['prize_numerique'].apply(categorize_prize)

        # ÉTAPE 8: Calculer la durée du tournoi en jours
        if 'date_debut' in df_clean.columns and 'date_fin' in df_clean.columns:
            df_clean['date_debut_dt'] = pd.to_datetime(df_clean['date_debut'], errors='coerce')
            df_clean['date_fin_dt'] = pd.to_datetime(df_clean['date_fin'], errors='coerce')
            df_clean['duree_jours'] = (df_clean['date_fin_dt'] - df_clean['date_debut_dt']).dt.days + 1
            df_clean['duree_jours'] = df_clean['duree_jours'].fillna(1)
        else:
            df_clean['duree_jours'] = 1

        # S'assurer que les colonnes nécessaires existent
        if 'organisateur' not in df_clean.columns:
            df_clean['organisateur'] = 'Inconnu'
        if 'statut' not in df_clean.columns:
            df_clean['statut'] = 'Planifié'

        # ÉTAPE 9: Générer un ID unique
        df_clean['tournoi_uid'] = df_clean.apply(
            lambda row: self.validator.generate_hash_id(
                str(row.get('nom', 'Tournoi')), 
                str(row.get('date_debut', ''))
            ),
            axis=1
        )

        logger.info(f"Nettoyage terminé: {len(df_clean)} tournois nettoyés")
        return df_clean

    def clean_points_data(self, df):
        """
        Nettoie les données des points.
        
        Étapes de nettoyage:
        1. Valide les types de points
        2. Standardise les zones du court
        3. Valide les durées de points
        4. Valide les coups gagnants
        5. Valide les erreurs adverses
        6. Catégorise les points
        7. Calcule l'efficacité
        8. Génère un ID unique
        """
        logger.info("Début du nettoyage des données points...")

        if df.empty:
            logger.warning("Aucune donnée de points à nettoyer")
            return df

        df_clean = df.copy()

        # ÉTAPE 1: Valider les types de points
        valid_types = ['Service Ace', 'Rally Gagnant', 'Erreur Adverse', 'Double Faute', 'Let']
        df_clean['type_point_valide'] = df_clean['type_point'].isin(valid_types)

        # ÉTAPE 2: Standardiser les zones
        df_clean['zone_court'] = df_clean['zone_court'].str.strip()

        # ÉTAPE 3: Valider les durées de points (en secondes)
        df_clean['duree_point'] = pd.to_numeric(df_clean['duree_point'], errors='coerce')
        # Une durée normale est entre 1 et 60 secondes
        df_clean['duree_point'] = df_clean['duree_point'].apply(
            lambda x: x if 1 <= x <= 60 else 10  # 10 secondes par défaut
        )

        # ÉTAPE 4: Valider les coups gagnants
        valid_shots = ['Service', 'Volée', 'Smash', 'Bandeja', 'Vibora', 'Amorti', 'Contre-paroi', 'Passing Shot']
        df_clean['coup_gagnant_valide'] = df_clean['coup_gagnant'].isin(valid_shots) | df_clean['coup_gagnant'].isna()

        # ÉTAPE 5: Valider les erreurs adverses
        valid_errors = ['Double Faute', 'Filet', 'Sortie', 'Faute de pied']
        df_clean['erreur_adverse_valide'] = df_clean['erreur_adverse'].isin(valid_errors) | df_clean['erreur_adverse'].isna()

        # ÉTAPE 6: Catégoriser les points
        def categorize_point(row):
            """Catégorise le point selon son type"""
            if row['type_point'] == 'Service Ace':
                return 'Service'
            elif row['type_point'] == 'Double Faute':
                return 'Erreur'
            elif pd.notna(row['coup_gagnant']):
                return 'Attaque'
            elif pd.notna(row['erreur_adverse']):
                return 'Erreur adverse'
            else:
                return 'Échange'
        
        df_clean['categorie_point'] = df_clean.apply(categorize_point, axis=1)

        # ÉTAPE 7: Calculer l'efficacité (si c'est un point gagné par service ou attaque)
        df_clean['efficace'] = df_clean['categorie_point'].isin(['Service', 'Attaque'])

        # ÉTAPE 8: Générer un ID unique
        df_clean['point_uid'] = df_clean.apply(
            lambda row: self.validator.generate_hash_id(
                str(row['id_match']), 
                str(row['numero_jeu']), 
                str(row['numero_point'])
            ),
            axis=1
        )

        logger.info(f"Nettoyage terminé: {len(df_clean)} points nettoyés")
        return df_clean

    def clean_all_data(self):
        """
        Nettoie toutes les données du projet.
        
        Cette fonction:
        1. Charge tous les fichiers CSV
        2. Nettoie chaque type de données
        3. Calcule des statistiques
        4. Sauvegarde les données nettoyées
        5. Génère un rapport
        """
        logger.info("=== DÉBUT DU NETTOYAGE COMPLET ===")

        # ÉTAPE 1: Charger les données brutes depuis les fichiers CSV
        print("Chargement des données...")
        players_df = self.file_handler.load_csv(DATA_FILES['joueurs'])
        matches_df = self.file_handler.load_csv(DATA_FILES['matchs'])
        tournaments_df = self.file_handler.load_csv(DATA_FILES['tournois'])
        points_df = self.file_handler.load_csv(DATA_FILES['points'])

        # ÉTAPE 2: Nettoyer chaque dataset
        print("Nettoyage des données...")
        cleaned_players = self.clean_players_data(players_df)
        cleaned_tournaments = self.clean_tournaments_data(tournaments_df)
        cleaned_matches = self.clean_matches_data(matches_df, cleaned_players)
        cleaned_points = self.clean_points_data(points_df)

        # ÉTAPE 3: Calculer des statistiques
        print("Calcul des statistiques...")
        player_stats = self.transformer.calculate_player_stats(cleaned_matches, cleaned_players)
        tournament_stats = self.transformer.aggregate_tournament_stats(cleaned_tournaments, cleaned_matches)

        # ÉTAPE 4: Sauvegarder les données nettoyées
        print("Sauvegarde des données nettoyées...")
        output_dir = DATA_SUBDIRS['output']

        self.file_handler.save_csv(cleaned_players, output_dir / 'joueurs_nettoyes.csv')
        self.file_handler.save_csv(cleaned_matches, output_dir / 'matchs_nettoyes.csv')
        self.file_handler.save_csv(cleaned_tournaments, output_dir / 'tournois_nettoyes.csv')
        self.file_handler.save_csv(cleaned_points, output_dir / 'points_nettoyes.csv')
        self.file_handler.save_csv(player_stats, output_dir / 'statistiques_joueurs.csv')
        self.file_handler.save_csv(tournament_stats, output_dir / 'statistiques_tournois.csv')

        # ÉTAPE 5: Générer un rapport de nettoyage
        self.generate_cleaning_report(
            cleaned_players, cleaned_matches, cleaned_tournaments, cleaned_points,
            player_stats, tournament_stats
        )

        logger.info("=== NETTOYAGE TERMINÉ ===")

        return {
            'joueurs': cleaned_players,
            'matchs': cleaned_matches,
            'tournois': cleaned_tournaments,
            'points': cleaned_points,
            'stats_joueurs': player_stats,
            'stats_tournois': tournament_stats
        }

    def generate_cleaning_report(self, *dataframes):
        """
        Génère un rapport de nettoyage avec des statistiques.
        
        Le rapport contient:
        - Le nombre de lignes et colonnes pour chaque dataset
        - Les colonnes avec beaucoup de valeurs manquantes
        - Le total de lignes traitées
        """
        report_lines = []

        report_lines.append("=== RAPPORT DE NETTOYAGE DES DONNÉES ===")
        report_lines.append(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report_lines.append("")

        dataset_names = [
            'Joueurs nettoyés',
            'Matchs nettoyés',
            'Tournois nettoyés',
            'Points nettoyés',
            'Statistiques joueurs',
            'Statistiques tournois'
        ]

        for name, df in zip(dataset_names, dataframes):
            report_lines.append(f"{name}:")
            report_lines.append(f"  - Lignes: {len(df)}")
            report_lines.append(f"  - Colonnes: {len(df.columns)}")

            if not df.empty:
                # Calculer le pourcentage de valeurs manquantes
                missing_rates = (df.isnull().sum() / len(df) * 100).round(2)
                high_missing = missing_rates[missing_rates > 20]

                if not high_missing.empty:
                    report_lines.append("  - Colonnes avec >20% valeurs manquantes:")
                    for col, rate in high_missing.items():
                        report_lines.append(f"    * {col}: {rate}%")

            report_lines.append("")

        # Ajouter des métriques globales
        total_rows = sum(len(df) for df in dataframes)
        report_lines.append(f"TOTAL LIGNES: {total_rows}")
        report_lines.append(f"DATASETS: {len(dataframes)}")

        # Sauvegarder le rapport
        report_path = DATA_SUBDIRS['output'] / 'rapport_nettoyage.txt'
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(report_lines))

        logger.info(f"Rapport de nettoyage sauvegardé: {report_path}")


def main():
    """
    Fonction principale du script.
    
    Cette fonction est appelée quand on exécute le script directement.
    """
    # Configurer le logging pour voir les messages
    import logging
    logging.basicConfig(level=logging.INFO)

    # Créer un nettoyeur de données
    cleaner = DataCleaner()
    
    # Nettoyer toutes les données
    cleaned_data = cleaner.clean_all_data()

    # Afficher un résumé
    print(f"\n✓ Données nettoyées sauvegardées dans: {DATA_SUBDIRS['output']}")
    print("\nFichiers générés:")
    print("  - joueurs_nettoyes.csv")
    print("  - matchs_nettoyes.csv")
    print("  - tournois_nettoyes.csv")
    print("  - points_nettoyes.csv")
    print("  - statistiques_joueurs.csv")
    print("  - statistiques_tournois.csv")
    print("  - rapport_nettoyage.txt")


if __name__ == "__main__":
    main()
