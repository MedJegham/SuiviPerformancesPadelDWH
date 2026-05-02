import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import re
import logging
from typing import Optional, Dict, List, Any
import hashlib
import json

logger = logging.getLogger(__name__)


class DataValidator:
    """Classe pour valider et nettoyer les données"""

    @staticmethod
    def validate_date(date_str: str, date_format: str = '%Y-%m-%d') -> Optional[str]:
        """Valider et formater une date"""
        if pd.isna(date_str) or date_str == '':
            return None

        try:
            # Essayer de parser la date
            if isinstance(date_str, str):
                # Nettoyer la string
                date_str = str(date_str).strip()

                # Gérer différents formats
                formats = [
                    '%Y-%m-%d',
                    '%d/%m/%Y',
                    '%d-%m-%Y',
                    '%d.%m.%Y',
                    '%d %B %Y',
                    '%d %b %Y'
                ]

                for fmt in formats:
                    try:
                        date_obj = datetime.strptime(date_str, fmt)
                        return date_obj.strftime('%Y-%m-%d')
                    except ValueError:
                        continue

                # Si aucun format ne correspond
                logger.warning(f"Format de date non reconnu: {date_str}")
                return None

            elif isinstance(date_str, datetime):
                return date_str.strftime('%Y-%m-%d')

        except Exception as e:
            logger.error(f"Erreur validation date {date_str}: {e}")
            return None

    @staticmethod
    def validate_score(score_str: str) -> Dict[str, Any]:
        """Valider et parser un score de padel"""
        if pd.isna(score_str) or score_str == '':
            return {'valid': False, 'sets': [], 'winner': None}

        try:
            score_str = str(score_str).strip()
            sets = score_str.split()

            set_scores = []
            games_player1 = 0
            games_player2 = 0

            for set_score in sets:
                if '-' in set_score:
                    games = set_score.split('-')
                    if len(games) == 2:
                        try:
                            g1 = int(games[0])
                            g2 = int(games[1])
                            set_scores.append({'player1': g1, 'player2': g2})

                            if g1 > g2:
                                games_player1 += 1
                            else:
                                games_player2 += 1
                        except ValueError:
                            continue

            # Déterminer le gagnant
            winner = 1 if games_player1 > games_player2 else 2 if games_player2 > games_player1 else 0

            return {
                'valid': True,
                'original': score_str,
                'sets': set_scores,
                'games_player1': games_player1,
                'games_player2': games_player2,
                'winner': winner,
                'total_sets': len(set_scores)
            }

        except Exception as e:
            logger.error(f"Erreur validation score {score_str}: {e}")
            return {
                'valid': False, 
                'sets': [], 
                'winner': None,
                'games_player1': 0,
                'games_player2': 0,
                'total_sets': 0,
                'original': str(score_str) if score_str else ''
            }

    @staticmethod
    def validate_phone(phone_str: str) -> Optional[str]:
        """Valider et formater un numéro de téléphone tunisien"""
        if pd.isna(phone_str) or phone_str == '':
            return None

        try:
            phone = str(phone_str).strip()

            # Supprimer tous les caractères non numériques
            phone_digits = re.sub(r'\D', '', phone)

            # Format tunisien: +216 XX XXX XXX
            if len(phone_digits) == 8:
                # Format local sans indicatif
                return f"+216 {phone_digits[:2]} {phone_digits[2:5]} {phone_digits[5:]}"
            elif len(phone_digits) == 9:
                # Format avec 0
                if phone_digits.startswith('0'):
                    return f"+216 {phone_digits[1:3]} {phone_digits[3:6]} {phone_digits[6:]}"
            elif len(phone_digits) == 12:
                # Format complet +216XXXXXXXXX
                if phone_digits.startswith('216'):
                    return f"+{phone_digits[:3]} {phone_digits[3:5]} {phone_digits[5:8]} {phone_digits[8:]}"

            return phone  # Retourner tel quel si format non reconnu

        except Exception as e:
            logger.error(f"Erreur validation téléphone {phone_str}: {e}")
            return None

    @staticmethod
    def validate_email(email_str: str) -> Optional[str]:
        """Valider un email"""
        if pd.isna(email_str) or email_str == '':
            return None

        try:
            email = str(email_str).strip().lower()

            # Pattern basique d'email
            pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'

            if re.match(pattern, email):
                return email
            else:
                logger.warning(f"Email invalide: {email}")
                return None

        except Exception as e:
            logger.error(f"Erreur validation email {email_str}: {e}")
            return None

    @staticmethod
    def generate_hash_id(*args) -> str:
        """Générer un ID hash à partir de plusieurs valeurs"""
        combined = '_'.join(str(arg) for arg in args)
        return hashlib.md5(combined.encode()).hexdigest()[:16]


class DataTransformer:
    """Classe pour transformer les données"""

    @staticmethod
    def extract_datetime_features(df: pd.DataFrame, date_column: str) -> pd.DataFrame:
        """Extraire des features temporelles d'une colonne date"""
        if date_column not in df.columns:
            return df

        df_temp = df.copy()

        # Convertir en datetime
        df_temp[date_column] = pd.to_datetime(df_temp[date_column], errors='coerce')

        # Extraire les features
        df_temp[f'{date_column}_year'] = df_temp[date_column].dt.year
        df_temp[f'{date_column}_month'] = df_temp[date_column].dt.month
        df_temp[f'{date_column}_quarter'] = df_temp[date_column].dt.quarter
        df_temp[f'{date_column}_week'] = df_temp[date_column].dt.isocalendar().week
        df_temp[f'{date_column}_day'] = df_temp[date_column].dt.day
        df_temp[f'{date_column}_weekday'] = df_temp[date_column].dt.weekday + 1  # 1 = Lundi
        df_temp[f'{date_column}_is_weekend'] = df_temp[date_column].dt.weekday >= 5

        # Saison
        def get_season(month):
            if month in [12, 1, 2]:
                return 'Hiver'
            elif month in [3, 4, 5]:
                return 'Printemps'
            elif month in [6, 7, 8]:
                return 'Été'
            else:
                return 'Automne'

        df_temp[f'{date_column}_season'] = df_temp[date_column].dt.month.apply(get_season)

        return df_temp

    @staticmethod
    def calculate_player_stats(matches_df: pd.DataFrame, players_df: pd.DataFrame) -> pd.DataFrame:
        """Calculer les statistiques des joueurs"""

        # Copier les données
        matches = matches_df.copy()
        players = players_df.copy()

        # Initialiser les colonnes de stats
        player_stats = []

        for _, player in players.iterrows():
            player_id = player['id_joueur']

            # Matchs où le joueur est présent
            player_matches = matches[
                (matches['id_equipe1'].astype(str).str.contains(str(player_id))) |
                (matches['id_equipe2'].astype(str).str.contains(str(player_id)))
                ].copy()

            if len(player_matches) > 0:
                # Statistiques basiques
                total_matches = len(player_matches)
                wins = len(player_matches[player_matches['gagnant'] == player_id])
                losses = total_matches - wins

                win_rate = (wins / total_matches * 100) if total_matches > 0 else 0

                # Durée moyenne
                avg_duration = player_matches['duree_min'].mean() if 'duree_min' in player_matches.columns else 0

                stats = {
                    'id_joueur': player_id,
                    'total_matches': total_matches,
                    'wins': wins,
                    'losses': losses,
                    'win_rate': round(win_rate, 2),
                    'avg_duration_min': round(avg_duration, 1),
                    'first_match': player_matches['date'].min(),
                    'last_match': player_matches['date'].max()
                }

                player_stats.append(stats)

        return pd.DataFrame(player_stats)

    @staticmethod
    def aggregate_tournament_stats(tournaments_df: pd.DataFrame, matches_df: pd.DataFrame) -> pd.DataFrame:
        """Agréger les statistiques par tournoi"""

        tournaments = tournaments_df.copy()
        matches = matches_df.copy()

        # Convertir les dates
        matches['date'] = pd.to_datetime(matches['date'], errors='coerce')

        tournament_stats = []

        for _, tournament in tournaments.iterrows():
            tournoi_id = tournament['id_tournoi']
            tournoi_nom = tournament['nom']

            # Matchs du tournoi
            tournoi_matches = matches[matches['id_tournoi'] == tournoi_id]

            if len(tournoi_matches) > 0:
                stats = {
                    'id_tournoi': tournoi_id,
                    'nom_tournoi': tournoi_nom,
                    'total_matchs': len(tournoi_matches),
                    'date_debut': tournoi_matches['date'].min(),
                    'date_fin': tournoi_matches['date'].max(),
                    'duree_moyenne': tournoi_matches[
                        'duree_min'].mean() if 'duree_min' in tournoi_matches.columns else 0,
                    'duree_totale': tournoi_matches['duree_min'].sum() if 'duree_min' in tournoi_matches.columns else 0,
                    'participants_uniques': len(set(
                        list(tournoi_matches['id_equipe1'].unique()) +
                        list(tournoi_matches['id_equipe2'].unique())
                    )),
                    'surface': tournament.get('surface', 'Inconnue'),
                    'ville': tournament.get('ville', 'Inconnue')
                }

                tournament_stats.append(stats)

        return pd.DataFrame(tournament_stats)


class FileHandler:
    """Classe pour gérer les fichiers"""

    @staticmethod
    def load_csv(file_path, **kwargs):
        """Charger un fichier CSV avec gestion d'erreurs"""
        try:
            df = pd.read_csv(file_path, **kwargs)
            logger.info(f"Fichier chargé: {file_path} ({len(df)} lignes)")
            return df
        except Exception as e:
            logger.error(f"Erreur chargement {file_path}: {e}")
            return pd.DataFrame()

    @staticmethod
    def save_csv(df, file_path, index=False, **kwargs):
        """Sauvegarder un DataFrame en CSV"""
        try:
            df.to_csv(file_path, index=index, **kwargs)
            logger.info(f"Fichier sauvegardé: {file_path} ({len(df)} lignes)")
            return True
        except Exception as e:
            logger.error(f"Erreur sauvegarde {file_path}: {e}")
            return False

    @staticmethod
    def load_json(file_path):
        """Charger un fichier JSON"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            logger.info(f"Fichier JSON chargé: {file_path}")
            return data
        except Exception as e:
            logger.error(f"Erreur chargement JSON {file_path}: {e}")
            return {}

    @staticmethod
    def save_json(data, file_path, indent=2):
        """Sauvegarder en JSON"""
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=indent, ensure_ascii=False)
            logger.info(f"Fichier JSON sauvegardé: {file_path}")
            return True
        except Exception as e:
            logger.error(f"Erreur sauvegarde JSON {file_path}: {e}")
            return False


def setup_logging():
    """Configurer le logging"""
    from pathlib import Path
    
    # S'assurer que le dossier logs existe
    logs_dir = Path('logs')
    logs_dir.mkdir(exist_ok=True)
    
    log_file = logs_dir / 'padel_dwh.log'
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(str(log_file), encoding='utf-8'),
            logging.StreamHandler()
        ]
    )