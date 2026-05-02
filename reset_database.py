#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script pour réinitialiser les tables du Data Warehouse
Vide les tables pour permettre un rechargement propre
"""

import psycopg2
import os

# Configuration
DB_CONFIG = {
    'host': os.getenv('PGHOST', 'localhost'),
    'user': os.getenv('PGUSER', 'postgres'),
    'password': os.getenv('PGPASSWORD', 'admin'),
    'port': int(os.getenv('PGPORT', '5432')),
    'database': 'padel_dwh'
}

def reset_tables():
    """Vider les tables du Data Warehouse"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        print("Réinitialisation des tables...")
        
        # Vider les tables dans l'ordre (tables de faits d'abord, puis dimensions)
        tables_to_truncate = [
            'fait_points',
            'fait_matchs',
            'dim_type_point',
            'dim_equipe',
            'dim_arbitre',
            'dim_tournoi',
            'dim_joueur',
            'dim_temps'
        ]
        
        for table in tables_to_truncate:
            try:
                cursor.execute(f"TRUNCATE TABLE {table} CASCADE;")
                print(f"  ✅ Table {table} vidée")
            except Exception as e:
                print(f"  ⚠️  Erreur pour {table}: {e}")
        
        conn.commit()
        cursor.close()
        conn.close()
        
        print("\n✅ Tables réinitialisées avec succès!")
        print("Vous pouvez maintenant réexécuter l'ETL.")
        return True
        
    except Exception as e:
        print(f"❌ Erreur: {e}")
        return False

if __name__ == "__main__":
    print("="*60)
    print("RÉINITIALISATION DES TABLES DU DATA WAREHOUSE")
    print("="*60)
    print("\n⚠️  ATTENTION: Cette opération va vider toutes les tables!")
    print("   Toutes les données seront supprimées.")
    
    confirmation = input("\nVoulez-vous continuer? (oui/non): ")
    if confirmation.lower() == 'oui':
        reset_tables()
    else:
        print("Opération annulée.")




