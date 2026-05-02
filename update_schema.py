#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script pour mettre à jour le schéma SQL dans la base de données
"""

import psycopg2
import os
from pathlib import Path

# Configuration
DB_CONFIG = {
    'host': os.getenv('PGHOST', 'localhost'),
    'user': os.getenv('PGUSER', 'postgres'),
    'password': os.getenv('PGPASSWORD', 'admin'),
    'port': int(os.getenv('PGPORT', '5432')),
    'database': 'padel_dwh'
}

def update_schema():
    """Mettre à jour le schéma SQL"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        print("Mise à jour du schéma SQL...")
        
        # Supprimer les contraintes existantes
        print("  - Suppression des anciennes contraintes...")
        cursor.execute("ALTER TABLE dim_tournoi DROP CONSTRAINT IF EXISTS chk_niveau;")
        cursor.execute("ALTER TABLE dim_tournoi DROP CONSTRAINT IF EXISTS chk_surface;")
        
        # Recréer les contraintes avec les nouvelles valeurs
        print("  - Création des nouvelles contraintes...")
        cursor.execute("""
            ALTER TABLE dim_tournoi 
            ADD CONSTRAINT chk_niveau CHECK (niveau IS NULL OR niveau IN ('Amateur', 'Semi-professionnel', 'Professionnel', 'International'));
        """)
        
        cursor.execute("""
            ALTER TABLE dim_tournoi 
            ADD CONSTRAINT chk_surface CHECK (surface IS NULL OR surface IN ('Gazon', 'Terre battue', 'Dur', 'Synthetique', 'Artificial Grass', 'Cement', 'Sand', 'Clay'));
        """)
        
        conn.commit()
        cursor.close()
        conn.close()
        
        print("✅ Schéma mis à jour avec succès!")
        return True
        
    except Exception as e:
        print(f"❌ Erreur: {e}")
        return False

if __name__ == "__main__":
    print("="*60)
    print("MISE À JOUR DU SCHÉMA SQL")
    print("="*60)
    print("\n⚠️  IMPORTANT: Vous devez re-nettoyer les données après cette mise à jour!")
    print("   Exécutez: python main.py -> Option 1 (Nettoyer les données)")
    
    confirmation = input("\nVoulez-vous continuer? (oui/non): ")
    if confirmation.lower() == 'oui':
        update_schema()
        print("\n✅ Maintenant, re-nettoyez les données avec le nouveau mapping!")
    else:
        print("Opération annulée.")

