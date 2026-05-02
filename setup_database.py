#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script d'initialisation de la base de données
Crée la base de données et exécute les scripts SQL
"""

import sys
import psycopg2
from pathlib import Path
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import getpass

# Configuration par défaut
# Vous pouvez modifier ces valeurs ou utiliser des variables d'environnement
import os

DB_CONFIG = {
    'host': os.getenv('PGHOST', 'localhost'),
    'user': os.getenv('PGUSER', 'postgres'),
    'password': os.getenv('PGPASSWORD', 'admin'),  # Mot de passe par défaut pour pgAdmin
    'port': int(os.getenv('PGPORT', '5432'))
}

DB_NAME = 'padel_dwh'


def create_database():
    """Créer la base de données si elle n'existe pas"""
    try:
        # Se connecter à PostgreSQL (base par défaut)
        # Utiliser 'postgres' comme base par défaut pour créer la nouvelle base
        conn_config = DB_CONFIG.copy()
        conn_config['database'] = 'postgres'  # Se connecter à la base par défaut
        
        # Gérer le mot de passe de manière robuste
        password = conn_config['password']
        if password:
            # Convertir en string si nécessaire, en gérant l'encodage
            if not isinstance(password, str):
                try:
                    password = str(password)
                except (UnicodeError, UnicodeDecodeError):
                    # Si échec, essayer avec latin-1 puis utf-8
                    if isinstance(password, bytes):
                        password = password.decode('latin-1')
                    else:
                        password = str(password).encode('latin-1').decode('utf-8', errors='replace')
        else:
            password = ''
        
        # Utiliser une connexion avec gestion d'erreur améliorée
        # Ne pas spécifier client_encoding pour éviter les problèmes d'encodage
        conn = psycopg2.connect(
            host=str(conn_config['host']),
            database=str(conn_config['database']),
            user=str(conn_config['user']),
            password=password,
            port=int(conn_config['port']),
            connect_timeout=10
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = conn.cursor()
        
        # Vérifier si la base existe
        cursor.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s",
            (DB_NAME,)
        )
        
        exists = cursor.fetchone()
        
        if exists:
            print(f"✅ La base de données '{DB_NAME}' existe déjà.")
        else:
            # Créer la base de données
            # Utiliser une requête paramétrée pour éviter les problèmes d'encodage
            cursor.execute(
                "SELECT pg_encoding_to_char(encoding) FROM pg_database WHERE datname = 'template0'"
            )
            encoding_result = cursor.fetchone()
            encoding = encoding_result[0] if encoding_result else 'UTF8'
            
            cursor.execute(f"CREATE DATABASE {DB_NAME} ENCODING '{encoding}'")
            print(f"✅ Base de données '{DB_NAME}' créée avec succès.")
        
        cursor.close()
        conn.close()
        return True
        
    except UnicodeDecodeError as e:
        print(f"❌ Erreur d'encodage: {e}")
        print("💡 Vérifiez que votre mot de passe PostgreSQL ne contient pas de caractères spéciaux")
        print("   ou modifiez le mot de passe dans setup_database.py")
        return False
    except psycopg2.OperationalError as e:
        print(f"❌ Erreur de connexion à PostgreSQL: {e}")
        print("💡 Vérifiez que:")
        print("   - PostgreSQL est démarré")
        print("   - Les identifiants dans setup_database.py sont corrects")
        print("   - Le port 5432 est accessible")
        return False
    except psycopg2.Error as e:
        print(f"❌ Erreur PostgreSQL: {e}")
        return False


def execute_sql_file(conn, filepath):
    """Exécuter un fichier SQL"""
    try:
        # Essayer différents encodages
        encodings = ['utf-8', 'latin-1', 'cp1252']
        sql = None
        
        for encoding in encodings:
            try:
                with open(filepath, 'r', encoding=encoding) as f:
                    sql = f.read()
                break
            except UnicodeDecodeError:
                continue
        
        if sql is None:
            raise Exception(f"Impossible de lire le fichier avec les encodages: {encodings}")
        
        cursor = conn.cursor()
        cursor.execute(sql)
        conn.commit()
        cursor.close()
        
        print(f"✅ Script SQL exécuté: {filepath.name}")
        return True
        
    except UnicodeDecodeError as e:
        print(f"❌ Erreur d'encodage lors de la lecture de {filepath.name}: {e}")
        conn.rollback()
        return False
    except Exception as e:
        print(f"❌ Erreur lors de l'exécution de {filepath.name}: {e}")
        conn.rollback()
        return False


def setup_schema():
    """Créer le schéma de la base de données"""
    sql_dir = Path(__file__).parent / 'sql'
    
    # Se connecter à la base de données
    try:
        # Gérer le mot de passe de manière robuste
        password = DB_CONFIG['password']
        if password:
            if not isinstance(password, str):
                try:
                    password = str(password)
                except (UnicodeError, UnicodeDecodeError):
                    if isinstance(password, bytes):
                        password = password.decode('latin-1')
                    else:
                        password = str(password).encode('latin-1').decode('utf-8', errors='replace')
        else:
            password = ''
        
        # Se connecter sans spécifier client_encoding pour éviter les problèmes
        conn = psycopg2.connect(
            host=str(DB_CONFIG['host']),
            database=DB_NAME,
            user=str(DB_CONFIG['user']),
            password=password,
            port=int(DB_CONFIG['port']),
            connect_timeout=10
        )
        
        print(f"\n📊 Création du schéma dans '{DB_NAME}'...")
        
        # Exécuter les scripts SQL dans l'ordre
        sql_files = [
            sql_dir / 'create_schema.sql',
            sql_dir / 'insert_reference_data.sql'
        ]
        
        for sql_file in sql_files:
            if sql_file.exists():
                execute_sql_file(conn, sql_file)
            else:
                print(f"⚠️  Fichier non trouvé: {sql_file}")
        
        conn.close()
        print("\n✅ Schéma créé avec succès!")
        return True
        
    except UnicodeDecodeError as e:
        print(f"❌ Erreur d'encodage: {e}")
        print("💡 Vérifiez que votre mot de passe PostgreSQL ne contient pas de caractères spéciaux")
        return False
    except psycopg2.OperationalError as e:
        print(f"❌ Erreur de connexion: {e}")
        print("\n💡 Vérifiez que:")
        print("   - PostgreSQL est démarré")
        print("   - La base de données 'padel_dwh' existe")
        print("   - Les identifiants dans setup_database.py sont corrects")
        return False
    except psycopg2.Error as e:
        print(f"❌ Erreur PostgreSQL: {e}")
        return False


def main():
    """Fonction principale"""
    print("="*60)
    print("INITIALISATION DE LA BASE DE DONNÉES")
    print("="*60)
    
    print("\n📝 Configuration:")
    print(f"   Host: {DB_CONFIG['host']}")
    print(f"   Port: {DB_CONFIG['port']}")
    print(f"   User: {DB_CONFIG['user']}")
    print(f"   Database: {DB_NAME}")
    print(f"   Password: {'*' * len(str(DB_CONFIG['password'])) if DB_CONFIG['password'] else '(vide)'}")
    
    # Proposer de modifier le mot de passe si nécessaire
    print("\n💡 Si vous avez des problèmes d'encodage avec le mot de passe:")
    print("   - Utilisez la variable d'environnement PGPASSWORD")
    print("   - Ou saisissez-le maintenant (recommandé si problème d'encodage)")
    
    # Proposer de saisir le mot de passe si problème d'encodage
    use_custom_password = input("\nVoulez-vous saisir le mot de passe maintenant? (oui/non, défaut: non): ").strip().lower()
    if use_custom_password == 'oui':
        custom_password = getpass.getpass("Mot de passe PostgreSQL: ")
        if custom_password:
            DB_CONFIG['password'] = custom_password
            print("✅ Mot de passe mis à jour.")
    
    # Demander confirmation
    confirmation = input("\nVoulez-vous continuer? (oui/non): ")
    if confirmation.lower() != 'oui':
        print("Opération annulée.")
        return
    
    # Créer la base de données
    if not create_database():
        return
    
    # Créer le schéma
    if not setup_schema():
        return
    
    print("\n" + "="*60)
    print("✅ INITIALISATION TERMINÉE")
    print("="*60)
    print("\nVous pouvez maintenant exécuter le processus ETL avec:")
    print("   python main.py")


if __name__ == "__main__":
    # Permettre de modifier la configuration
    import sys
    if len(sys.argv) > 1:
        if sys.argv[1] == '--help':
            print("Usage: python setup_database.py")
            print("\nModifiez DB_CONFIG dans le script pour changer la configuration.")
            sys.exit(0)
    
    main()

