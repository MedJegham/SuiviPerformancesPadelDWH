import sys
from pathlib import Path

scripts_dir = Path(__file__).parent.parent
if str(scripts_dir) not in sys.path:
    sys.path.insert(0, str(scripts_dir))

import matplotlib.pyplot as plt
import pandas as pd
from datetime import datetime
import psycopg2
import logging

# Essayer d'abord avec scripts.utils, puis avec utils
try:
    from scripts.utils.config import DB_CONFIG, DATA_SUBDIRS, VISUALIZATION_CONFIG
    from scripts.utils.helpers import FileHandler, setup_logging
except ImportError:
    from utils.config import DB_CONFIG, DATA_SUBDIRS, VISUALIZATION_CONFIG
    from utils.helpers import FileHandler, setup_logging

# Configurer le logging et le style
setup_logging()
logger = logging.getLogger(__name__)
plt.style.use(VISUALIZATION_CONFIG['style'])
colors = VISUALIZATION_CONFIG['colors']


class PadelDashboard:
    """Classe pour générer les tableaux de bord du padel"""

    def __init__(self):
        self.file_handler = FileHandler()
        self.connection = None
        self.figures = []

    def connect_to_db(self):
        """Se connecter à la base de données"""
        try:
            self.connection = psycopg2.connect(**DB_CONFIG)
            logger.info("Connexion à la base de données établie")
            return True
        except Exception as e:
            logger.error(f"Erreur connexion DB: {e}")
            return False

    def disconnect_db(self):
        """Fermer la connexion à la base de données"""
        if self.connection:
            self.connection.close()
            logger.info("Connexion DB fermée")

    def load_data_from_db(self):
        """Charger les données depuis le Data Warehouse"""
        if not self.connect_to_db():
            logger.warning("Connexion DB échouée, chargement depuis fichiers")
            return self.load_data_from_files()

        try:
            queries = {
                'joueurs': "SELECT * FROM dim_joueur LIMIT 1000",
                'matchs': "SELECT * FROM fait_matchs LIMIT 1000",
                'tournois': "SELECT * FROM dim_tournoi LIMIT 1000",
                'stats_joueurs': """
                                 WITH joueur_matchs AS (
                                     SELECT 
                                         j.id_joueur,
                                         j.nom || ' ' || j.prenom as joueur,
                                         m.id_match,
                                         m.duree_min,
                                         CASE 
                                             WHEN (m.id_equipe1 = e.id_equipe AND m.gagnant = m.id_equipe1) 
                                               OR (m.id_equipe2 = e.id_equipe AND m.gagnant = m.id_equipe2) 
                                             THEN 1 ELSE 0 
                                         END as victoire
                                     FROM dim_joueur j
                                     JOIN dim_equipe e ON e.joueur1_id = j.id_joueur OR e.joueur2_id = j.id_joueur
                                     JOIN fait_matchs m ON m.id_equipe1 = e.id_equipe OR m.id_equipe2 = e.id_equipe
                                 )
                                 SELECT 
                                     joueur,
                                     COUNT(DISTINCT id_match) as total_matchs,
                                     SUM(victoire) as victoires,
                                     ROUND(AVG(duree_min), 1) as duree_moyenne,
                                     CASE 
                                         WHEN COUNT(DISTINCT id_match) > 0 THEN
                                             ROUND(SUM(victoire) * 100.0 / COUNT(DISTINCT id_match), 2)
                                         ELSE 0 
                                     END as taux_victoire
                                 FROM joueur_matchs
                                 GROUP BY id_joueur, joueur
                                 HAVING COUNT(DISTINCT id_match) > 0
                                 ORDER BY victoires DESC, taux_victoire DESC
                                 LIMIT 20
                                 """,
                'stats_tournois': """
                                  SELECT t.nom,
                                         t.ville,
                                         t.surface,
                                         COUNT(DISTINCT m.id_match) as nombre_matchs,
                                         ROUND(AVG(m.duree_min), 1) as duree_moyenne
                                  FROM dim_tournoi t
                                  LEFT JOIN fait_matchs m ON m.id_tournoi = t.id_tournoi
                                  GROUP BY t.id_tournoi, t.nom, t.ville, t.surface
                                  ORDER BY nombre_matchs DESC
                                  LIMIT 15
                                  """
            }

            data = {}
            for key, query in queries.items():
                data[key] = pd.read_sql(query, self.connection)
                logger.info(f"Données {key} chargées: {len(data[key])} lignes")

            self.disconnect_db()
            return data

        except Exception as e:
            logger.error(f"Erreur chargement DB: {e}")
            self.disconnect_db()
            return self.load_data_from_files()

    def load_data_from_files(self):
        """Charger les données depuis les fichiers CSV"""
        logger.info("Chargement des données depuis les fichiers...")

        data_dir = DATA_SUBDIRS['output']

        files_to_load = {
            'joueurs': 'joueurs_nettoyes.csv',
            'matchs': 'matchs_nettoyes.csv',
            'tournois': 'tournois_nettoyes.csv',
            'stats_joueurs': 'statistiques_joueurs.csv',
            'stats_tournois': 'statistiques_tournois.csv'
        }

        data = {}
        for key, filename in files_to_load.items():
            filepath = data_dir / filename
            data[key] = self.file_handler.load_csv(filepath)
            logger.info(f"Fichier {filename} chargé: {len(data[key])} lignes")

        return data

    def create_performance_dashboard(self, data):
        """Créer le dashboard des performances"""
        logger.info("Création du dashboard des performances...")

        # Créer une figure avec 6 sous-graphiques (3 lignes x 2 colonnes)
        # Les 5 graphiques + 1 tableau récapitulatif
        fig = plt.figure(figsize=(16, 14))
        fig.suptitle('Dashboard des Performances - Padel Tunisie', fontsize=18, fontweight='bold', y=0.99)

        # 1. Tournois par ville
        ax1 = plt.subplot(3, 2, 1)
        if 'tournois' in data and not data['tournois'].empty:
            city_counts = data['tournois']['ville'].value_counts().head(8)
            if len(city_counts) > 0:
                bars = ax1.bar(city_counts.index, city_counts.values, color=colors[0])
                ax1.set_xlabel('Ville', fontsize=11)
                ax1.set_ylabel('Nombre de tournois', fontsize=11)
                ax1.set_title('Tournois par ville', fontsize=12, fontweight='bold')
                ax1.set_xticklabels(city_counts.index, rotation=45, ha='right', fontsize=9)

                # Ajouter les valeurs
                for bar in bars:
                    height = bar.get_height()
                    if height is not None and not pd.isna(height):
                        ax1.text(bar.get_x() + bar.get_width() / 2, height, f'{int(height)}',
                                 ha='center', va='bottom', fontsize=9)
            else:
                ax1.text(0.5, 0.5, 'Données non disponibles', ha='center', va='center', fontsize=11)
                ax1.set_title('Tournois par Ville', fontsize=12, fontweight='bold')
        else:
            ax1.text(0.5, 0.5, 'Données non disponibles', ha='center', va='center', fontsize=11)
            ax1.set_title('Tournois par Ville', fontsize=12, fontweight='bold')

        # 2. Répartition par niveau
        ax2 = plt.subplot(3, 2, 2)
        if 'tournois' in data and not data['tournois'].empty and 'niveau' in data['tournois'].columns:
            level_counts = data['tournois']['niveau'].value_counts()
            if len(level_counts) > 0:
                wedges, texts, autotexts = ax2.pie(
                    level_counts.values,
                    labels=level_counts.index,
                    autopct='%1.1f%%',
                    colors=colors[:len(level_counts)],
                    startangle=90
                )
                ax2.set_title('Répartition par niveau', fontsize=12, fontweight='bold')
                for autotext in autotexts:
                    autotext.set_color('white')
                    autotext.set_fontweight('bold')
                    autotext.set_fontsize(9)
            else:
                ax2.text(0.5, 0.5, 'Données non disponibles', ha='center', va='center', fontsize=11)
                ax2.set_title('Répartition Niveau', fontsize=12, fontweight='bold')
        else:
            ax2.text(0.5, 0.5, 'Données non disponibles', ha='center', va='center', fontsize=11)
            ax2.set_title('Répartition Niveau', fontsize=12, fontweight='bold')

        # 3. Distribution des âges
        ax3 = plt.subplot(3, 2, 3)
        if 'joueurs' in data and not data['joueurs'].empty and 'age' in data['joueurs'].columns:
            ages = data['joueurs']['age'].dropna()
            if len(ages) > 0:
                ax3.hist(ages, bins=15, color=colors[1], edgecolor='black', alpha=0.7)
                ax3.set_xlabel('Âge', fontsize=11)
                ax3.set_ylabel('Nombre de joueurs', fontsize=11)
                ax3.set_title('Distribution des âges', fontsize=12, fontweight='bold')
                ax3.grid(True, alpha=0.3)

                # Ajouter des statistiques
                mean_age = ages.mean()
                median_age = ages.median()
                ax3.axvline(mean_age, color='red', linestyle='--', label=f'Moyenne: {mean_age:.1f}')
                ax3.axvline(median_age, color='green', linestyle='--', label=f'Médiane: {median_age:.1f}')
                ax3.legend(fontsize=9)
            else:
                ax3.text(0.5, 0.5, 'Données non disponibles', ha='center', va='center', fontsize=11)
                ax3.set_title('Distribution Âges', fontsize=12, fontweight='bold')
        else:
            ax3.text(0.5, 0.5, 'Données non disponibles', ha='center', va='center', fontsize=11)
            ax3.set_title('Distribution Âges', fontsize=12, fontweight='bold')

        # 4. Classement moyen par ville
        ax4 = plt.subplot(3, 2, 4)
        if 'joueurs' in data and not data['joueurs'].empty:
            if 'classement' in data['joueurs'].columns and 'ville' in data['joueurs'].columns:
                ranking_by_city = data['joueurs'].groupby('ville')['classement'].mean().sort_values(ascending=False).head(8)
                if len(ranking_by_city) > 0:
                    bars = ax4.barh(ranking_by_city.index, ranking_by_city.values, color=colors[2])
                    ax4.set_xlabel('Classement moyen', fontsize=11)
                    ax4.set_title('Classement moyen par ville', fontsize=12, fontweight='bold')
                    ax4.invert_yaxis()
                    ax4.grid(axis='x', alpha=0.3)
                    for bar in bars:
                        width = bar.get_width()
                        if width is not None and not pd.isna(width):
                            ax4.text(width, bar.get_y() + bar.get_height() / 2, f'{int(width)}',
                                     ha='left', va='center', fontsize=9)
                else:
                    ax4.text(0.5, 0.5, 'Données non disponibles', ha='center', va='center', fontsize=11)
                    ax4.set_title('Classement par Ville', fontsize=12, fontweight='bold')
            else:
                ax4.text(0.5, 0.5, 'Données non disponibles', ha='center', va='center', fontsize=11)
                ax4.set_title('Classement par Ville', fontsize=12, fontweight='bold')
        else:
            ax4.text(0.5, 0.5, 'Données non disponibles', ha='center', va='center', fontsize=11)
            ax4.set_title('Classement par Ville', fontsize=12, fontweight='bold')

        # 5. Répartition par genre
        ax5 = plt.subplot(3, 2, 5)
        if 'joueurs' in data and not data['joueurs'].empty:
            if 'genre' in data['joueurs'].columns:
                genre_counts = data['joueurs']['genre'].value_counts()
                if len(genre_counts) > 0:
                    wedges, texts, autotexts = ax5.pie(
                        genre_counts.values,
                        labels=genre_counts.index,
                        autopct='%1.1f%%',
                        colors=colors[:len(genre_counts)],
                        startangle=90
                    )
                    ax5.set_title('Répartition par genre', fontsize=12, fontweight='bold')
                    for autotext in autotexts:
                        autotext.set_color('white')
                        autotext.set_fontweight('bold')
                        autotext.set_fontsize(9)
                else:
                    ax5.text(0.5, 0.5, 'Données non disponibles', ha='center', va='center', fontsize=11)
                    ax5.set_title('Répartition Genre', fontsize=12, fontweight='bold')
            else:
                ax5.text(0.5, 0.5, 'Données non disponibles', ha='center', va='center', fontsize=11)
                ax5.set_title('Répartition Genre', fontsize=12, fontweight='bold')
        else:
            ax5.text(0.5, 0.5, 'Données non disponibles', ha='center', va='center', fontsize=11)
            ax5.set_title('Répartition Genre', fontsize=12, fontweight='bold')

        # 6. Tableau récapitulatif (fusionné dans le dashboard)
        ax6 = plt.subplot(3, 2, 6)
        ax6.axis('off')
        
        # Créer un tableau de métriques
        metrics = []

        if 'joueurs' in data and not data['joueurs'].empty:
            metrics.append(('Joueurs', len(data['joueurs'])))

        if 'matchs' in data and not data['matchs'].empty:
            metrics.append(('Matchs', len(data['matchs'])))

        if 'tournois' in data and not data['tournois'].empty:
            metrics.append(('Tournois', len(data['tournois'])))

        if 'stats_joueurs' in data and not data['stats_joueurs'].empty:
            if 'victoires' in data['stats_joueurs'].columns:
                total_wins = data['stats_joueurs']['victoires'].fillna(0).sum()
                metrics.append(('Victoires totales', int(total_wins)))
            if 'taux_victoire' in data['stats_joueurs'].columns:
                avg_win_rate = data['stats_joueurs']['taux_victoire'].fillna(0).mean()
                metrics.append(('Taux victoire moyen', f'{avg_win_rate:.1f}%'))

        if 'stats_tournois' in data and not data['stats_tournois'].empty:
            if 'nb_matchs' in data['stats_tournois'].columns:
                total_tournament_matches = data['stats_tournois']['nb_matchs'].fillna(0).sum()
                metrics.append(('Matchs en tournoi', int(total_tournament_matches)))

        if len(metrics) > 0:
            # Créer le tableau
            table_data = [['Métrique', 'Valeur']] + metrics
            table = ax6.table(cellText=table_data, cellLoc='center', loc='center', colWidths=[0.5, 0.3])

            # Styliser le tableau
            table.auto_set_font_size(False)
            table.set_fontsize(10)
            table.scale(1.0, 2.0)

            # Colorer l'en-tête
            for i in range(2):
                table[(0, i)].set_facecolor('#4C72B0')
                table[(0, i)].set_text_props(weight='bold', color='white')

            # Alterner les couleurs des lignes
            for i in range(1, len(table_data)):
                color = '#F0F0F0' if i % 2 == 0 else '#FFFFFF'
                for j in range(2):
                    table[(i, j)].set_facecolor(color)
            
            ax6.set_title('Récapitulatif', fontsize=12, fontweight='bold', pad=10)
        else:
            ax6.text(0.5, 0.5, 'Données non disponibles', ha='center', va='center', fontsize=11)
            ax6.set_title('Récapitulatif', fontsize=12, fontweight='bold')

        plt.tight_layout(rect=[0, 0, 1, 0.97])
        self.figures.append(fig)

        # Sauvegarder le dashboard (une seule figure maintenant)
        output_path = DATA_SUBDIRS['output'] / 'dashboard_performances.png'
        fig.savefig(output_path, dpi=VISUALIZATION_CONFIG['dpi'], bbox_inches='tight')
        logger.info(f"Dashboard sauvegardé: {output_path}")

        return fig


    def run_all_dashboards(self):
        """Exécuter tous les dashboards"""
        logger.info("=== GÉNÉRATION DES DASHBOARDS ===")

        # Charger les données
        data = self.load_data_from_db()

        # Créer le dashboard unique (fusionné)
        dashboard = self.create_performance_dashboard(data)

        # Afficher le dashboard
        plt.show()

        logger.info("=== DASHBOARD GÉNÉRÉ AVEC SUCCÈS ===")

        return {
            'dashboard': dashboard
        }


def main():
    """Fonction principale"""
    print("=== GÉNÉRATEUR DE DASHBOARDS PADEL ===")
    print("Ce script va générer des visualisations avec Matplotlib\n")

    dashboard = PadelDashboard()

    # Demander confirmation
    confirmation = input("Voulez-vous générer le dashboard? (oui/non): ")

    if confirmation.lower() == 'oui':
        print("\nGénération en cours...")
        dashboards = dashboard.run_all_dashboards()

        print(f"\n✅ Dashboard généré avec succès!")
        print(f"📊 Fichier sauvegardé dans: {DATA_SUBDIRS['output']}")
        print("   - dashboard_performances.png")

        # Demander si on veut afficher
        show = input("\nVoulez-vous afficher le dashboard? (oui/non): ")
        if show.lower() == 'oui':
            plt.show()
    else:
        print("Génération annulée.")


if __name__ == "__main__":
    main()