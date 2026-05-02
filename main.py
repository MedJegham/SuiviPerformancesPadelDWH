"""
Script principal pour le projet Data Warehouse Padel
Conforme au cahier des charges du cours Data Warehouse

Ce script orchestre l'ensemble du processus :
1. Nettoyage des données avec Pandas
2. Processus ETL avec pygramETL
3. Génération des tableaux de bord avec Matplotlib
"""

import sys
from pathlib import Path
import logging
from datetime import datetime

# Ajouter le répertoire scripts au path
sys.path.insert(0, str(Path(__file__).parent / 'scripts'))

from scripts.utils.config import DATA_SUBDIRS
from scripts.utils.helpers import setup_logging
from scripts.etl.data_cleaning import DataCleaner
from scripts.etl.etl_padel import PadelETL
from scripts.visualization.dashboard import PadelDashboard

# Configurer le logging
setup_logging()
logger = logging.getLogger(__name__)


def print_banner():
    """Afficher la bannière du projet"""
    banner = """
    ╔══════════════════════════════════════════════════════════════╗
    ║                                                              ║
    ║     DATA WAREHOUSE - SUIVI DES PERFORMANCES EN PADEL         ║
    ║                                                              ║
    ╚══════════════════════════════════════════════════════════════╝
    """
    print(banner)


def print_menu():
    """Afficher le menu principal"""
    menu = """
    ═══════════════════════════════════════════════════════════════
    MENU PRINCIPAL
    ═══════════════════════════════════════════════════════════════
    
    1. Nettoyer les données (Pandas)
    2. Exécuter le processus ETL (pygramETL)
    3. Générer les tableaux de bord (Matplotlib)
    4. Exécuter tout le processus (1 → 2 → 3)
    5. Quitter
    
    ═══════════════════════════════════════════════════════════════
    """
    print(menu)


def step_1_clean_data():
    """Étape 1: Nettoyage des données avec Pandas"""
    print("\n" + "="*60)
    print("ÉTAPE 1: NETTOYAGE DES DONNÉES (PANDAS)")
    print("="*60)
    
    try:
        cleaner = DataCleaner()
        cleaner.clean_all_data()
        print("\n✅ Nettoyage des données terminé avec succès!")
        print(f"📁 Fichiers nettoyés sauvegardés dans: {DATA_SUBDIRS['output']}")
        return True
    except Exception as e:
        logger.error(f"Erreur lors du nettoyage: {e}")
        print(f"\n❌ Erreur lors du nettoyage: {e}")
        return False


def step_2_run_etl():
    """Étape 2: Processus ETL avec pygramETL"""
    print("\n" + "="*60)
    print("ÉTAPE 2: PROCESSUS ETL (PYGRAMETL)")
    print("="*60)
    print("⚠️  Assurez-vous que:")
    print("   - PostgreSQL est démarré")
    print("   - La base de données 'padel_dwh' existe")
    print("   - Le schéma SQL a été créé (sql/create_schema.sql)")
    
    confirmation = input("\nVoulez-vous continuer? (oui/non): ")
    if confirmation.lower() != 'oui':
        print("Processus ETL annulé.")
        return False
    
    try:
        etl = PadelETL()
        success = etl.run_full_etl()
        
        if success:
            print("\n✅ Processus ETL terminé avec succès!")
            print(f"📊 Rapport ETL sauvegardé dans: {DATA_SUBDIRS['output']}")
            return True
        else:
            print("\n❌ Le processus ETL a échoué. Voir les logs pour plus de détails.")
            return False
    except Exception as e:
        logger.error(f"Erreur lors de l'ETL: {e}")
        print(f"\n❌ Erreur lors de l'ETL: {e}")
        return False


def step_3_generate_dashboards():
    """Étape 3: Génération des tableaux de bord avec Matplotlib"""
    print("\n" + "="*60)
    print("ÉTAPE 3: GÉNÉRATION DES TABLEAUX DE BORD (MATPLOTLIB)")
    print("="*60)
    
    try:
        dashboard = PadelDashboard()
        dashboards = dashboard.run_all_dashboards()
        
        print("\n✅ Tableaux de bord générés avec succès!")
        print(f"📊 Fichiers sauvegardés dans: {DATA_SUBDIRS['output']}")
        print("   - dashboard_performances.png")
        
        show = input("\nVoulez-vous afficher les dashboards? (oui/non): ")
        if show.lower() == 'oui':
            import matplotlib.pyplot as plt
            plt.show()
        
        return True
    except Exception as e:
        logger.error(f"Erreur lors de la génération des dashboards: {e}")
        print(f"\n❌ Erreur lors de la génération des dashboards: {e}")
        return False


def run_full_process():
    """Exécuter tout le processus complet"""
    print("\n" + "="*60)
    print("EXÉCUTION COMPLÈTE DU PROCESSUS")
    print("="*60)
    
    steps = [
        ("Nettoyage des données", step_1_clean_data),
        ("Processus ETL", step_2_run_etl),
        ("Génération des dashboards", step_3_generate_dashboards)
    ]
    
    results = []
    start_time = datetime.now()
    
    for step_name, step_func in steps:
        print(f"\n▶ Exécution: {step_name}...")
        result = step_func()
        results.append((step_name, result))
        
        if not result:
            print(f"\n⚠️  L'étape '{step_name}' a échoué.")
            continue_choice = input("Voulez-vous continuer avec les étapes suivantes? (oui/non): ")
            if continue_choice.lower() != 'oui':
                break
    
    # Résumé
    end_time = datetime.now()
    duration = (end_time - start_time).total_seconds()
    
    print("\n" + "="*60)
    print("RÉSUMÉ DE L'EXÉCUTION")
    print("="*60)
    for step_name, result in results:
        status = "✅ Succès" if result else "❌ Échec"
        print(f"  {step_name}: {status}")
    print(f"\n⏱️  Durée totale: {duration:.2f} secondes")
    print("="*60)


def main():
    """Fonction principale"""
    print_banner()
    
    while True:
        print_menu()
        choice = input("Votre choix (1-5): ").strip()
        
        if choice == '1':
            step_1_clean_data()
        elif choice == '2':
            step_2_run_etl()
        elif choice == '3':
            step_3_generate_dashboards()
        elif choice == '4':
            run_full_process()
        elif choice == '5':
            print("\n👋 Au revoir!")
            break
        else:
            print("\n❌ Choix invalide. Veuillez choisir entre 1 et 5.")
        
        input("\nAppuyez sur Entrée pour continuer...")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  Processus interrompu par l'utilisateur.")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Erreur fatale: {e}", exc_info=True)
        print(f"\n❌ Erreur fatale: {e}")
        sys.exit(1)

