import sys
from pathlib import Path

# Ajouter le répertoire parent au path pour les imports
# Si on est appelé depuis main.py, le path est déjà configuré
# Sinon, on ajoute scripts/ au path
scripts_dir = Path(__file__).parent.parent
if str(scripts_dir) not in sys.path:
    sys.path.insert(0, str(scripts_dir))

import pygrametl
from pygrametl.datasources import CSVSource, SQLSource
from pygrametl.tables import Dimension, FactTable, CachedDimension
import psycopg2
import pandas as pd
import logging
from datetime import datetime

# Essayer d'abord avec scripts.utils, puis avec utils
try:
    from scripts.utils.config import DB_CONFIG, DATA_SUBDIRS, ETL_CONFIG
    from scripts.utils.helpers import FileHandler, setup_logging
except ImportError:
    from utils.config import DB_CONFIG, DATA_SUBDIRS, ETL_CONFIG
    from utils.helpers import FileHandler, setup_logging

# Configurer le logging
setup_logging()
logger = logging.getLogger(__name__)


class PadelETL:
    """Classe principale ETL pour le projet padel"""

    def __init__(self):
        self.connection = None
        self.wrapper = None
        self.file_handler = FileHandler()

    def connect_to_db(self):
        """Établir la connexion à PostgreSQL"""
        try:
            self.connection = psycopg2.connect(**DB_CONFIG)
            self.wrapper = pygrametl.ConnectionWrapper(connection=self.connection)
            logger.info("Connexion à PostgreSQL établie")
            
            # Mettre à jour le schéma si nécessaire
            self.update_schema_constraints()
            
            return True
        except Exception as e:
            logger.error(f"Erreur connexion PostgreSQL: {e}")
            return False
    
    def update_schema_constraints(self):
        """Mettre à jour les contraintes du schéma si nécessaire"""
        try:
            cursor = self.connection.cursor()
            
            # Supprimer les anciennes contraintes
            cursor.execute("ALTER TABLE dim_tournoi DROP CONSTRAINT IF EXISTS chk_niveau;")
            cursor.execute("ALTER TABLE dim_tournoi DROP CONSTRAINT IF EXISTS chk_surface;")
            
            # Recréer les contraintes avec les nouvelles valeurs
            cursor.execute("""
                ALTER TABLE dim_tournoi 
                ADD CONSTRAINT chk_niveau CHECK (niveau IS NULL OR niveau IN ('Amateur', 'Semi-professionnel', 'Professionnel', 'International'));
            """)
            
            cursor.execute("""
                ALTER TABLE dim_tournoi 
                ADD CONSTRAINT chk_surface CHECK (surface IS NULL OR surface IN ('Gazon', 'Terre battue', 'Dur', 'Synthetique', 'Artificial Grass', 'Cement', 'Sand', 'Clay'));
            """)
            
            self.connection.commit()
            cursor.close()
            logger.info("Contraintes du schéma mises à jour")
            
        except Exception as e:
            logger.warning(f"Impossible de mettre à jour les contraintes (peut-être déjà à jour): {e}")
            self.connection.rollback()

    def disconnect_db(self):
        """Fermer la connexion à la base de données"""
        if self.wrapper:
            self.wrapper.close()
            logger.info("Connexion PostgreSQL fermée")

    def create_dimensions(self):
        """Créer les objets de dimensions pygramETL"""

        # Dimension Temps
        self.dim_temps = Dimension(
            name='dim_temps',
            key='id_temps',
            attributes=[
                'date_complete',
                'jour',
                'mois',
                'trimestre',
                'annee',
                'semaine',
                'jour_semaine',
                'est_weekend',
                'saison'
            ]
        )

        # Dimension Joueur
        self.dim_joueur = CachedDimension(
            name='dim_joueur',
            key='id_joueur',
            attributes=[
                'nom',
                'prenom',
                'age',
                'classement',
                'main_dominante',
                'experience_ans',
                'ville',
                'telephone',
                'email',
                'genre',
                'joueur_uid'
            ],
            lookupatts=['joueur_uid']
        )

        # Dimension Tournoi
        self.dim_tournoi = CachedDimension(
            name='dim_tournoi',
            key='id_tournoi',
            attributes=[
                'nom',
                'niveau',
                'surface',
                'ville',
                'pays',
                'prize_premier',
                'organisateur',
                'statut',
                'date_debut',
                'date_fin',
                'tournoi_uid',
                'source'
            ],
            lookupatts=['tournoi_uid']
        )

        # Dimension Équipe
        self.dim_equipe = CachedDimension(
            name='dim_equipe',
            key='id_equipe',
            attributes=[
                'joueur1_id',
                'joueur2_id',
                'nom_equipe',
                'date_formation',
                'statut',
                'entraineur_id'
            ]
        )

        # Dimension Type Point
        self.dim_type_point = Dimension(
            name='dim_type_point',
            key='id_type_point',
            attributes=[
                'type_point',
                'categorie_point',
                'description'
            ]
        )

        logger.info("Dimensions pygramETL créées")

    def create_fact_tables(self):
        """Créer les objets de tables de faits"""

        # Fait Matchs
        self.fait_matchs = FactTable(
            name='fait_matchs',
            keyrefs=[
                'id_temps',
                'id_tournoi',
                'id_equipe1',
                'id_equipe2',
                'id_arbitre'
            ],
            measures=[
                'score',
                'duree_min',
                'gagnant',
                'sets_joueur1',
                'sets_joueur2',
                'total_sets',
                'diff_sets',
                'intensite',
                'score_valide',
                'match_uid'
            ]
        )

        # Fait Points
        self.fait_points = FactTable(
            name='fait_points',
            keyrefs=[
                'id_match',
                'id_temps_point',
                'id_joueur_gagnant',
                'id_type_point',
                'id_zone_court'
            ],
            measures=[
                'numero_jeu',
                'numero_point',
                'zone_court',
                'service_joueur',
                'duree_point',
                'coup_gagnant',
                'erreur_adverse',
                'categorie_point',
                'efficace',
                'point_uid'
            ]
        )

        logger.info("Tables de faits pygramETL créées")

    def extract_data(self):
        """Extraire les données depuis les fichiers CSV avec pygramETL CSVSource"""
        logger.info("Extraction des données...")

        # Charger les données nettoyées
        data_dir = DATA_SUBDIRS['output']

        # Utiliser CSVSource de pygramETL pour l'extraction
        # CSVSource est la méthode recommandée selon la documentation pygramETL
        # Note: CSVSource est un itérateur, on le convertit en liste pour pouvoir le réutiliser
        try:
            # Extraire avec CSVSource et convertir en liste pour réutilisation
            with open(str(data_dir / 'joueurs_nettoyes.csv'), 'r', encoding='utf-8') as f:
                joueurs_csv = CSVSource(f, delimiter=',')
                self.joueurs_source = list(joueurs_csv)
            
            with open(str(data_dir / 'matchs_nettoyes.csv'), 'r', encoding='utf-8') as f:
                matchs_csv = CSVSource(f, delimiter=',')
                self.matchs_source = list(matchs_csv)
            
            with open(str(data_dir / 'tournois_nettoyes.csv'), 'r', encoding='utf-8') as f:
                tournois_csv = CSVSource(f, delimiter=',')
                self.tournois_source = list(tournois_csv)
            
            # Points et équipes peuvent être optionnels
            points_file = data_dir / 'points_nettoyes.csv'
            if points_file.exists():
                with open(str(points_file), 'r', encoding='utf-8') as f:
                    points_csv = CSVSource(f, delimiter=',')
                    self.points_source = list(points_csv)
            else:
                self.points_source = []
                logger.warning("Fichier points_nettoyes.csv non trouvé")
            
            equipes_file = DATA_SUBDIRS['tunisian'] / 'equipes.csv'
            if equipes_file.exists():
                with open(str(equipes_file), 'r', encoding='utf-8') as f:
                    equipes_csv = CSVSource(f, delimiter=',')
                    self.equipes_source = list(equipes_csv)
            else:
                self.equipes_source = []
                logger.warning("Fichier equipes.csv non trouvé")
            
            # Charger les arbitres
            arbitres_file = DATA_SUBDIRS['tunisian'] / 'arbitres.csv'
            if arbitres_file.exists():
                with open(str(arbitres_file), 'r', encoding='utf-8') as f:
                    arbitres_csv = CSVSource(f, delimiter=',')
                    self.arbitres_source = list(arbitres_csv)
            else:
                self.arbitres_source = []
                logger.warning("Fichier arbitres.csv non trouvé")
            
            logger.info(f"Données extraites: {len(self.joueurs_source)} joueurs, {len(self.matchs_source)} matchs")
            
            return {
                'joueurs': len(self.joueurs_source),
                'matchs': len(self.matchs_source),
                'tournois': len(self.tournois_source),
                'points': len(self.points_source) if hasattr(self, 'points_source') else 0,
                'equipes': len(self.equipes_source) if hasattr(self, 'equipes_source') else 0
            }
        except FileNotFoundError as e:
            logger.error(f"Fichier non trouvé: {e}")
            raise
        except Exception as e:
            logger.error(f"Erreur lors de l'extraction: {e}")
            raise

    def df_to_source(self, df):
        """Convertir un DataFrame pandas en source pygramETL (méthode alternative)"""
        # Convertir les NaN en None pour PostgreSQL
        df = df.where(pd.notnull(df), None)
        return list(df.to_dict('records'))

    def transform_time_dimension(self, date_str):
        """Transformer une date en enregistrement de dimension temps"""
        if not date_str:
            return None

        try:
            date_obj = datetime.strptime(str(date_str), '%Y-%m-%d')

            return {
                'date_complete': date_str,
                'jour': date_obj.day,
                'mois': date_obj.month,
                'trimestre': (date_obj.month - 1) // 3 + 1,
                'annee': date_obj.year,
                'semaine': date_obj.isocalendar()[1],
                'jour_semaine': date_obj.strftime('%A'),
                'est_weekend': date_obj.weekday() >= 5,
                'saison': self.get_season(date_obj.month)
            }
        except Exception as e:
            logger.warning(f"Erreur transformation date {date_str}: {e}")
            return None

    def get_season(self, month):
        """Obtenir la saison à partir du mois"""
        if month in [12, 1, 2]:
            return 'Hiver'
        elif month in [3, 4, 5]:
            return 'Printemps'
        elif month in [6, 7, 8]:
            return 'Été'
        else:
            return 'Automne'

    def load_dimensions(self):
        """Charger les dimensions dans le Data Warehouse"""
        logger.info("Chargement des dimensions...")

        # 1. Charger la dimension Temps
        time_records = set()
        time_data = []

        # Extraire les dates de toutes les sources
        dates_to_process = []

        # Dates des matchs
        for match in self.matchs_source:
            if 'date' in match and match['date']:
                dates_to_process.append(match['date'])

        # Dates des tournois
        for tournoi in self.tournois_source:
            if 'date_debut' in tournoi and tournoi['date_debut']:
                dates_to_process.append(tournoi['date_debut'])
            if 'date_fin' in tournoi and tournoi['date_fin']:
                dates_to_process.append(tournoi['date_fin'])

        # Créer les enregistrements de temps uniques
        for date_str in set(dates_to_process):
            time_record = self.transform_time_dimension(date_str)
            if time_record and time_record['date_complete'] not in time_records:
                time_data.append(time_record)
                time_records.add(time_record['date_complete'])

        # Charger dans la dimension avec gestion des doublons
        # Utiliser SQL direct pour gérer ON CONFLICT
        try:
            cursor = self.connection.cursor()
            for record in time_data:
                cursor.execute("""
                    INSERT INTO dim_temps (date_complete, jour, mois, trimestre, annee, semaine, jour_semaine, est_weekend, saison)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (date_complete) DO NOTHING
                """, (
                    record['date_complete'],
                    record['jour'],
                    record['mois'],
                    record['trimestre'],
                    record['annee'],
                    record['semaine'],
                    record['jour_semaine'],
                    record['est_weekend'],
                    record['saison']
                ))
            self.connection.commit()
            cursor.close()
            logger.info(f"Dimension Temps chargée: {len(time_data)} enregistrements vérifiés/ajoutés")
        except Exception as e:
            logger.warning(f"Erreur lors du chargement de dim_temps: {e}")
            self.connection.rollback()

        # 2. Charger la dimension Joueur avec gestion des doublons
        joueur_count = 0
        for joueur in self.joueurs_source:
            try:
                # Vérifier si le joueur existe déjà
                joueur_uid = joueur.get('joueur_uid')
                if joueur_uid:
                    cursor = self.connection.cursor()
                    cursor.execute("SELECT id_joueur FROM dim_joueur WHERE joueur_uid = %s", (joueur_uid,))
                    if cursor.fetchone():
                        cursor.close()
                        continue  # Joueur déjà présent, ignorer
                    cursor.close()
                
                # Transformer l'enregistrement
                joueur_record = {
                    'nom': joueur.get('nom'),
                    'prenom': joueur.get('prenom'),
                    'age': joueur.get('age'),
                    'classement': joueur.get('classement'),
                    'main_dominante': joueur.get('main_dominante'),
                    'experience_ans': joueur.get('experience_ans'),
                    'ville': joueur.get('ville'),
                    'telephone': joueur.get('telephone'),
                    'email': joueur.get('email'),
                    'genre': joueur.get('genre', 'Inconnu'),
                    'joueur_uid': joueur_uid
                }

                self.dim_joueur.insert(joueur_record)
                joueur_count += 1

            except Exception as e:
                # Si erreur de duplication, ignorer
                if 'duplicate' in str(e).lower() or 'unique' in str(e).lower():
                    logger.debug(f"Joueur {joueur.get('nom')} existe déjà, ignoré")
                else:
                    logger.error(f"Erreur chargement joueur {joueur.get('nom')}: {e}")

        logger.info(f"Dimension Joueur chargée: {joueur_count} enregistrements")

        # 3. Charger la dimension Tournoi
        tournoi_count = 0
        
        # Mapping des niveaux pour correspondre au schéma SQL
        niveau_mapping = {
            'National': 'Professionnel',
            'Régional': 'Semi-professionnel',
            'Regional': 'Semi-professionnel',
            'Local': 'Amateur',
            'International': 'International',
            'Amateur': 'Amateur',
            'Semi-professionnel': 'Semi-professionnel',
            'Professionnel': 'Professionnel'
        }
        
        for tournoi in self.tournois_source:
            try:
                # Mapper le niveau si nécessaire
                niveau_original = str(tournoi.get('niveau', 'Amateur')).strip()
                niveau_mappe = niveau_mapping.get(niveau_original, 'Amateur')
                
                # Log pour debug
                if niveau_original != niveau_mappe:
                    logger.debug(f"Mapping niveau: '{niveau_original}' -> '{niveau_mappe}'")
                
                # Vérifier si le tournoi existe déjà
                tournoi_uid = tournoi.get('tournoi_uid')
                if tournoi_uid:
                    cursor = self.connection.cursor()
                    cursor.execute("SELECT id_tournoi FROM dim_tournoi WHERE tournoi_uid = %s", (tournoi_uid,))
                    if cursor.fetchone():
                        cursor.close()
                        continue  # Tournoi déjà présent, ignorer
                    cursor.close()
                
                tournoi_record = {
                    'nom': tournoi.get('nom'),
                    'niveau': niveau_mappe,
                    'surface': tournoi.get('surface'),
                    'ville': tournoi.get('ville'),
                    'pays': 'Tunisie',
                    'prize_premier': tournoi.get('prize_premier') or tournoi.get('prix_premier'),
                    'organisateur': tournoi.get('organisateur'),
                    'statut': tournoi.get('statut'),
                    'date_debut': tournoi.get('date_debut'),
                    'date_fin': tournoi.get('date_fin'),
                    'tournoi_uid': tournoi_uid,
                    'source': 'Local'
                }

                self.dim_tournoi.insert(tournoi_record)
                tournoi_count += 1

            except Exception as e:
                # Si erreur de duplication, ignorer
                if 'duplicate' in str(e).lower() or 'unique' in str(e).lower():
                    logger.debug(f"Tournoi {tournoi.get('nom')} existe déjà, ignoré")
                else:
                    logger.error(f"Erreur chargement tournoi {tournoi.get('nom')}: {e}")
                try:
                    self.wrapper.rollback()
                    # Réessayer la transaction
                    self.wrapper.commit()
                except:
                    pass

        logger.info(f"Dimension Tournoi chargée: {tournoi_count} enregistrements")

        # 4. Charger la dimension Équipe (après les joueurs)
        equipe_count = 0
        cursor = self.connection.cursor()
        for equipe in self.equipes_source:
            try:
                # Vérifier que les joueurs existent
                joueur1_id = equipe.get('joueur1_id')
                joueur2_id = equipe.get('joueur2_id')
                
                if joueur1_id:
                    cursor.execute("SELECT id_joueur FROM dim_joueur WHERE id_joueur = %s", (joueur1_id,))
                    if not cursor.fetchone():
                        logger.warning(f"Joueur1 ID {joueur1_id} non trouvé pour équipe {equipe.get('nom_equipe')}")
                        continue
                
                if joueur2_id:
                    cursor.execute("SELECT id_joueur FROM dim_joueur WHERE id_joueur = %s", (joueur2_id,))
                    if not cursor.fetchone():
                        logger.warning(f"Joueur2 ID {joueur2_id} non trouvé pour équipe {equipe.get('nom_equipe')}")
                        continue
                
                equipe_record = {
                    'joueur1_id': joueur1_id,
                    'joueur2_id': joueur2_id,
                    'nom_equipe': equipe.get('nom_equipe'),
                    'date_formation': equipe.get('date_formation'),
                    'statut': equipe.get('statut'),
                    'entraineur_id': equipe.get('entraineur_id')
                }

                self.dim_equipe.insert(equipe_record)
                equipe_count += 1

            except Exception as e:
                # Si erreur de duplication, ignorer
                if 'duplicate' in str(e).lower() or 'unique' in str(e).lower():
                    logger.debug(f"Équipe {equipe.get('nom_equipe')} existe déjà, ignoré")
                else:
                    logger.error(f"Erreur chargement équipe {equipe.get('nom_equipe')}: {e}")
        
        cursor.close()

        logger.info(f"Dimension Équipe chargée: {equipe_count} enregistrements")

        # 5. Charger la dimension Type Point (données de référence)
        # Utiliser SQL direct avec ON CONFLICT pour éviter les doublons
        types_points = [
            ('Service Ace', 'Service', 'Point gagné directement au service'),
            ('Rally Gagnant', 'Attaque', 'Point gagné pendant un échange'),
            ('Erreur Adverse', 'Erreur', 'Point gagné par erreur adverse'),
            ('Double Faute', 'Erreur', 'Deux fautes de service consécutives'),
            ('Let', 'Service', 'Service touchant le filet mais valide')
        ]

        try:
            cursor = self.connection.cursor()
            for type_point, categorie, description in types_points:
                cursor.execute("""
                    INSERT INTO dim_type_point (type_point, categorie_point, description)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (type_point) DO NOTHING
                """, (type_point, categorie, description))
            
            self.connection.commit()
            cursor.close()
            logger.info(f"Dimension Type Point: {len(types_points)} types vérifiés/ajoutés")
        except Exception as e:
            logger.warning(f"Erreur lors du chargement des types de points: {e}")
            self.connection.rollback()

        # 6. Charger la dimension Arbitre (avant les matchs)
        arbitre_count = 0
        if hasattr(self, 'arbitres_source') and self.arbitres_source:
            cursor = self.connection.cursor()
            for arbitre in self.arbitres_source:
                try:
                    # Vérifier si l'arbitre existe déjà
                    arbitre_id = arbitre.get('id_arbitre')
                    if arbitre_id:
                        cursor.execute("SELECT id_arbitre FROM dim_arbitre WHERE id_arbitre = %s", (arbitre_id,))
                        if cursor.fetchone():
                            continue  # Arbitre déjà présent
                    
                    # Insérer l'arbitre
                    cursor.execute("""
                        INSERT INTO dim_arbitre (id_arbitre, nom, prenom, niveau, experience_ans, ville, telephone, email, statut)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (id_arbitre) DO NOTHING
                    """, (
                        arbitre_id,
                        arbitre.get('nom'),
                        arbitre.get('prenom'),
                        arbitre.get('niveau'),
                        arbitre.get('experience_ans'),
                        arbitre.get('ville'),
                        arbitre.get('telephone'),
                        arbitre.get('email'),
                        arbitre.get('statut', 'Actif')
                    ))
                    arbitre_count += 1
                except Exception as e:
                    if 'duplicate' in str(e).lower() or 'unique' in str(e).lower():
                        logger.debug(f"Arbitre {arbitre.get('nom')} existe déjà, ignoré")
                    else:
                        logger.error(f"Erreur chargement arbitre {arbitre.get('nom')}: {e}")
            
            self.connection.commit()
            cursor.close()
            logger.info(f"Dimension Arbitre chargée: {arbitre_count} enregistrements")
        else:
            logger.warning("Aucune donnée d'arbitres à charger")

    def load_facts(self):
        """Charger les tables de faits"""
        logger.info("Chargement des tables de faits...")

        # 1. Charger les matchs
        match_count = 0
        
        # Créer un dictionnaire pour accès rapide aux tournois par id_tournoi
        tournois_dict = {}
        for tournoi in self.tournois_source:
            tournoi_id_key = tournoi.get('id_tournoi')
            if tournoi_id_key:
                tournois_dict[tournoi_id_key] = tournoi
        
        for match in self.matchs_source:
            try:
                # Obtenir les IDs des dimensions
                match_date = match.get('date')
                if not match_date:
                    logger.warning(f"Match sans date, ignoré: {match.get('id_match')}")
                    continue
                    
                # Récupérer l'ID de temps avec une requête SQL (car on utilise SQL direct pour l'insertion)
                cursor = self.connection.cursor()
                cursor.execute("SELECT id_temps FROM dim_temps WHERE date_complete = %s", (match_date,))
                time_result = cursor.fetchone()
                time_id = time_result[0] if time_result else None
                cursor.close()
                
                if not time_id:
                    logger.warning(f"Date non trouvée dans dim_temps: {match_date}")
                    continue

                # Chercher l'ID du tournoi avec SQL
                tournoi_id = None
                tournoi_uid = None
                match_tournoi_id = match.get('id_tournoi')
                if match_tournoi_id and match_tournoi_id in tournois_dict:
                    tournoi_uid = tournois_dict[match_tournoi_id].get('tournoi_uid')
                    if tournoi_uid:
                        cursor = self.connection.cursor()
                        cursor.execute("SELECT id_tournoi FROM dim_tournoi WHERE tournoi_uid = %s", (tournoi_uid,))
                        tournoi_result = cursor.fetchone()
                        tournoi_id = tournoi_result[0] if tournoi_result else None
                        cursor.close()

                # Vérifier que les équipes existent
                id_equipe1 = match.get('id_equipe1')
                id_equipe2 = match.get('id_equipe2')
                if id_equipe1:
                    cursor = self.connection.cursor()
                    cursor.execute("SELECT id_equipe FROM dim_equipe WHERE id_equipe = %s", (id_equipe1,))
                    if not cursor.fetchone():
                        cursor.close()
                        logger.warning(f"Équipe1 ID {id_equipe1} non trouvée pour match {match.get('id_match')}")
                        continue
                    cursor.close()
                
                if id_equipe2:
                    cursor = self.connection.cursor()
                    cursor.execute("SELECT id_equipe FROM dim_equipe WHERE id_equipe = %s", (id_equipe2,))
                    if not cursor.fetchone():
                        cursor.close()
                        logger.warning(f"Équipe2 ID {id_equipe2} non trouvée pour match {match.get('id_match')}")
                        continue
                    cursor.close()

                # Vérifier que l'arbitre existe
                id_arbitre = match.get('id_arbitre')
                if id_arbitre:
                    cursor = self.connection.cursor()
                    cursor.execute("SELECT id_arbitre FROM dim_arbitre WHERE id_arbitre = %s", (id_arbitre,))
                    if not cursor.fetchone():
                        cursor.close()
                        logger.warning(f"Arbitre ID {id_arbitre} non trouvé pour match {match.get('id_match')}, utilisation de NULL")
                        id_arbitre = None
                    else:
                        cursor.close()

                # Créer l'enregistrement de fait
                match_record = {
                    'id_temps': time_id,
                    'id_tournoi': tournoi_id,
                    'id_equipe1': id_equipe1,
                    'id_equipe2': id_equipe2,
                    'id_arbitre': match.get('id_arbitre'),
                    'score': match.get('score'),
                    'duree_min': match.get('duree_min'),
                    'gagnant': match.get('gagnant'),
                    'sets_joueur1': match.get('sets_joueur1'),
                    'sets_joueur2': match.get('sets_joueur2'),
                    'total_sets': match.get('total_sets'),
                    'diff_sets': match.get('diff_sets'),
                    'intensite': match.get('intensite'),
                    'score_valide': match.get('score_valid'),
                    'match_uid': match.get('match_uid')
                }

                self.fait_matchs.insert(match_record)
                match_count += 1

            except Exception as e:
                logger.error(f"Erreur chargement match {match.get('id_match')}: {e}")

        logger.info(f"Table Fait Matchs chargée: {match_count} enregistrements")

        # 2. Charger les points (si disponibles)
        if hasattr(self, 'points_source') and self.points_source:
            point_count = 0
            cursor = self.connection.cursor()
            
            # Créer un dictionnaire pour mapper les matchs aux dates
            match_dates = {}
            for match in self.matchs_source:
                match_id = match.get('id_match')
                match_date = match.get('date')
                if match_id and match_date:
                    match_dates[match_id] = match_date
            
            for point in self.points_source:
                try:
                    # Obtenir l'ID du match
                    match_id = point.get('id_match')
                    if not match_id:
                        continue
                    
                    # Obtenir la date du match pour trouver id_temps_point
                    match_date = match_dates.get(match_id)
                    id_temps_point = None
                    if match_date:
                        cursor.execute("SELECT id_temps FROM dim_temps WHERE date_complete = %s", (match_date,))
                        time_result = cursor.fetchone()
                        id_temps_point = time_result[0] if time_result else None
                    
                    # Obtenir l'ID du type de point
                    type_point = point.get('type_point')
                    id_type_point = None
                    if type_point:
                        cursor.execute("SELECT id_type_point FROM dim_type_point WHERE type_point = %s", (type_point,))
                        type_result = cursor.fetchone()
                        id_type_point = type_result[0] if type_result else None
                    
                    # Obtenir l'ID du joueur gagnant
                    id_joueur_gagnant = point.get('id_joueur_gagnant')
                    
                    # Zone court (simplifié - on utilise juste la zone comme string)
                    zone_court = point.get('zone_court', '')
                    id_zone_court = None  # Peut être NULL si pas de dimension zone
                    
                    # Créer l'enregistrement de point
                    point_record = {
                        'id_match': match_id,
                        'id_temps_point': id_temps_point,
                        'id_joueur_gagnant': id_joueur_gagnant,
                        'id_type_point': id_type_point,
                        'id_zone_court': id_zone_court,
                        'numero_jeu': point.get('numero_jeu'),
                        'numero_point': point.get('numero_point'),
                        'zone_court': zone_court,
                        'service_joueur': point.get('service_joueur'),
                        'duree_point': point.get('duree_point'),
                        'coup_gagnant': point.get('coup_gagnant'),
                        'erreur_adverse': point.get('erreur_adverse'),
                        'categorie_point': point.get('categorie_point'),
                        'efficace': point.get('efficace'),
                        'point_uid': point.get('point_uid')
                    }

                    self.fait_points.insert(point_record)
                    point_count += 1

                except Exception as e:
                    logger.error(f"Erreur chargement point: {e}")
            
            cursor.close()
            logger.info(f"Table Fait Points chargée: {point_count} enregistrements")

    def run_full_etl(self):
        """Exécuter le processus ETL complet"""
        logger.info("=== DÉBUT DU PROCESSUS ETL ===")
        start_time = datetime.now()

        try:
            # 1. Connexion à la base de données
            if not self.connect_to_db():
                raise Exception("Échec de connexion à la base de données")

            # 2. Créer les dimensions et tables de faits
            self.create_dimensions()
            self.create_fact_tables()

            # 3. Extraction
            extracted_data = self.extract_data()

            # 4. Transformation et Chargement
            self.load_dimensions()
            self.load_facts()

            # 5. Commit
            self.wrapper.commit()

            # Calculer le temps d'exécution
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()

            # Générer un rapport
            self.generate_etl_report(extracted_data, duration)

            logger.info(f"=== PROCESSUS ETL TERMINÉ EN {duration:.2f} SECONDES ===")
            return True

        except Exception as e:
            logger.error(f"Erreur lors de l'ETL: {e}")
            if self.wrapper:
                self.wrapper.rollback()
            return False
        finally:
            self.disconnect_db()

    def generate_etl_report(self, extracted_data, duration):
        """Générer un rapport de l'ETL"""
        report_lines = []

        report_lines.append("=== RAPPORT DE PROCESSUS ETL ===")
        report_lines.append(f"Date d'exécution: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report_lines.append(f"Durée totale: {duration:.2f} secondes")
        report_lines.append("")
        report_lines.append("DONNÉES EXTRACTÉES:")

        for key, value in extracted_data.items():
            if isinstance(value, (int, float)):
                report_lines.append(f"  - {key}: {value} lignes")
            else:
                report_lines.append(f"  - {key}: {len(value)} lignes")

        report_lines.append("")
        report_lines.append("TABLES CHARGÉES DANS LE DATA WAREHOUSE:")
        report_lines.append("  - dim_temps")
        report_lines.append("  - dim_joueur")
        report_lines.append("  - dim_tournoi")
        report_lines.append("  - dim_equipe")
        report_lines.append("  - dim_type_point")
        report_lines.append("  - fait_matchs")
        report_lines.append("  - fait_points")

        # Sauvegarder le rapport
        report_path = DATA_SUBDIRS['output'] / 'rapport_etl.txt'
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(report_lines))

        logger.info(f"Rapport ETL sauvegardé: {report_path}")


def main():
    """Fonction principale"""
    print("=== PROCESSUS ETL POUR LE PROJET PADEL ===")
    print("Ce script va:")
    print("1. Se connecter à PostgreSQL")
    print("2. Extraire les données nettoyées")
    print("3. Transformer et charger dans le Data Warehouse")
    print("4. Générer un rapport\n")

    etl = PadelETL()

    # Demander confirmation
    confirmation = input("Voulez-vous exécuter le processus ETL? (oui/non): ")

    if confirmation.lower() == 'oui':
        success = etl.run_full_etl()

        if success:
            print("\n✅ Processus ETL terminé avec succès!")
            print(f"📊 Rapports générés dans: {DATA_SUBDIRS['output']}")
        else:
            print("\n❌ Le processus ETL a échoué. Voir les logs pour plus de détails.")
    else:
        print("Processus annulé.")


if __name__ == "__main__":
    main()