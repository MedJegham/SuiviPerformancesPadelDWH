-- =====================================================
-- Script SQL pour créer le schéma du Data Warehouse Padel
-- Modèle: Schéma Étoile (Star Schema)
-- Base de données: PostgreSQL
-- =====================================================

-- Supprimer les tables existantes si elles existent (ordre inverse des dépendances)
DROP TABLE IF EXISTS fait_matchs CASCADE;
DROP TABLE IF EXISTS fait_points CASCADE;
DROP TABLE IF EXISTS dim_type_point CASCADE;
DROP TABLE IF EXISTS dim_equipe CASCADE;
DROP TABLE IF EXISTS dim_arbitre CASCADE;
DROP TABLE IF EXISTS dim_tournoi CASCADE;
DROP TABLE IF EXISTS dim_joueur CASCADE;
DROP TABLE IF EXISTS dim_temps CASCADE;
DROP TABLE IF EXISTS dim_club CASCADE;

-- =====================================================
-- DIMENSIONS
-- =====================================================

-- Dimension Temps
CREATE TABLE dim_temps (
    id_temps SERIAL PRIMARY KEY,
    date_complete DATE NOT NULL UNIQUE,
    jour INTEGER NOT NULL,
    mois INTEGER NOT NULL,
    trimestre INTEGER NOT NULL,
    annee INTEGER NOT NULL,
    semaine INTEGER NOT NULL,
    jour_semaine VARCHAR(20) NOT NULL,
    est_weekend BOOLEAN NOT NULL,
    saison VARCHAR(20) NOT NULL,
    CONSTRAINT chk_jour CHECK (jour >= 1 AND jour <= 31),
    CONSTRAINT chk_mois CHECK (mois >= 1 AND mois <= 12),
    CONSTRAINT chk_trimestre CHECK (trimestre >= 1 AND trimestre <= 4),
    CONSTRAINT chk_semaine CHECK (semaine >= 1 AND semaine <= 53)
);

-- Index pour améliorer les performances
CREATE INDEX idx_dim_temps_date ON dim_temps(date_complete);
CREATE INDEX idx_dim_temps_annee ON dim_temps(annee);
CREATE INDEX idx_dim_temps_mois ON dim_temps(mois);

-- Dimension Joueur
CREATE TABLE dim_joueur (
    id_joueur SERIAL PRIMARY KEY,
    nom VARCHAR(100) NOT NULL,
    prenom VARCHAR(100) NOT NULL,
    age INTEGER,
    classement INTEGER,
    main_dominante VARCHAR(10),
    experience_ans INTEGER,
    ville VARCHAR(100),
    telephone VARCHAR(20),
    email VARCHAR(255),
    genre VARCHAR(10),
    joueur_uid VARCHAR(100) UNIQUE,
    date_creation TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    date_modification TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_age CHECK (age IS NULL OR (age >= 16 AND age <= 100)),
    CONSTRAINT chk_classement CHECK (classement IS NULL OR classement > 0),
    CONSTRAINT chk_main_dominante CHECK (main_dominante IS NULL OR main_dominante IN ('Droite', 'Gauche'))
);

CREATE INDEX idx_dim_joueur_uid ON dim_joueur(joueur_uid);
CREATE INDEX idx_dim_joueur_nom ON dim_joueur(nom, prenom);
CREATE INDEX idx_dim_joueur_classement ON dim_joueur(classement);

-- Dimension Club
CREATE TABLE dim_club (
    id_club SERIAL PRIMARY KEY,
    nom VARCHAR(200) NOT NULL,
    ville VARCHAR(100),
    adresse TEXT,
    telephone VARCHAR(20),
    email VARCHAR(255),
    date_creation DATE,
    statut VARCHAR(20) DEFAULT 'Actif'
);

CREATE INDEX idx_dim_club_nom ON dim_club(nom);
CREATE INDEX idx_dim_club_ville ON dim_club(ville);

-- Dimension Tournoi
CREATE TABLE dim_tournoi (
    id_tournoi SERIAL PRIMARY KEY,
    nom VARCHAR(200) NOT NULL,
    niveau VARCHAR(50),
    surface VARCHAR(50),
    ville VARCHAR(100),
    pays VARCHAR(100) DEFAULT 'Tunisie',
    prize_premier DECIMAL(12, 2),
    organisateur VARCHAR(200),
    statut VARCHAR(20),
    date_debut DATE,
    date_fin DATE,
    tournoi_uid VARCHAR(100) UNIQUE,
    source VARCHAR(50) DEFAULT 'Local',
    CONSTRAINT chk_niveau CHECK (niveau IS NULL OR niveau IN ('Amateur', 'Semi-professionnel', 'Professionnel', 'International')),
    CONSTRAINT chk_surface CHECK (surface IS NULL OR surface IN ('Gazon', 'Terre battue', 'Dur', 'Synthetique', 'Artificial Grass', 'Cement', 'Sand', 'Clay'))
);

CREATE INDEX idx_dim_tournoi_uid ON dim_tournoi(tournoi_uid);
CREATE INDEX idx_dim_tournoi_nom ON dim_tournoi(nom);
CREATE INDEX idx_dim_tournoi_date ON dim_tournoi(date_debut, date_fin);

-- Dimension Équipe
CREATE TABLE dim_equipe (
    id_equipe SERIAL PRIMARY KEY,
    joueur1_id INTEGER,
    joueur2_id INTEGER,
    nom_equipe VARCHAR(200),
    date_formation DATE,
    statut VARCHAR(20) DEFAULT 'Actif',
    entraineur_id INTEGER,
    FOREIGN KEY (joueur1_id) REFERENCES dim_joueur(id_joueur) ON DELETE SET NULL,
    FOREIGN KEY (joueur2_id) REFERENCES dim_joueur(id_joueur) ON DELETE SET NULL
);

CREATE INDEX idx_dim_equipe_joueurs ON dim_equipe(joueur1_id, joueur2_id);
CREATE INDEX idx_dim_equipe_nom ON dim_equipe(nom_equipe);

-- Dimension Arbitre
CREATE TABLE dim_arbitre (
    id_arbitre SERIAL PRIMARY KEY,
    nom VARCHAR(100) NOT NULL,
    prenom VARCHAR(100) NOT NULL,
    niveau VARCHAR(50),
    experience_ans INTEGER,
    ville VARCHAR(100),
    telephone VARCHAR(20),
    email VARCHAR(255),
    statut VARCHAR(20) DEFAULT 'Actif'
);

CREATE INDEX idx_dim_arbitre_nom ON dim_arbitre(nom, prenom);

-- Dimension Type Point
CREATE TABLE dim_type_point (
    id_type_point SERIAL PRIMARY KEY,
    type_point VARCHAR(100) NOT NULL UNIQUE,
    categorie_point VARCHAR(50),
    description TEXT
);

-- =====================================================
-- TABLES DE FAITS
-- =====================================================

-- Table de faits: Matchs
CREATE TABLE fait_matchs (
    id_match SERIAL PRIMARY KEY,
    id_temps INTEGER NOT NULL,
    id_tournoi INTEGER,
    id_equipe1 INTEGER,
    id_equipe2 INTEGER,
    id_arbitre INTEGER,
    score VARCHAR(100),
    duree_min INTEGER,
    gagnant INTEGER, -- ID de l'équipe gagnante
    sets_joueur1 INTEGER DEFAULT 0,
    sets_joueur2 INTEGER DEFAULT 0,
    total_sets INTEGER,
    diff_sets INTEGER,
    intensite VARCHAR(20),
    score_valide BOOLEAN DEFAULT TRUE,
    match_uid VARCHAR(100) UNIQUE,
    date_creation TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (id_temps) REFERENCES dim_temps(id_temps),
    FOREIGN KEY (id_tournoi) REFERENCES dim_tournoi(id_tournoi) ON DELETE SET NULL,
    FOREIGN KEY (id_equipe1) REFERENCES dim_equipe(id_equipe) ON DELETE SET NULL,
    FOREIGN KEY (id_equipe2) REFERENCES dim_equipe(id_equipe) ON DELETE SET NULL,
    FOREIGN KEY (id_arbitre) REFERENCES dim_arbitre(id_arbitre) ON DELETE SET NULL,
    CONSTRAINT chk_duree CHECK (duree_min IS NULL OR duree_min > 0),
    CONSTRAINT chk_sets CHECK (sets_joueur1 >= 0 AND sets_joueur2 >= 0)
);

CREATE INDEX idx_fait_matchs_temps ON fait_matchs(id_temps);
CREATE INDEX idx_fait_matchs_tournoi ON fait_matchs(id_tournoi);
CREATE INDEX idx_fait_matchs_equipe1 ON fait_matchs(id_equipe1);
CREATE INDEX idx_fait_matchs_equipe2 ON fait_matchs(id_equipe2);
CREATE INDEX idx_fait_matchs_uid ON fait_matchs(match_uid);
CREATE INDEX idx_fait_matchs_gagnant ON fait_matchs(gagnant);

-- Table de faits: Points
CREATE TABLE fait_points (
    id_point SERIAL PRIMARY KEY,
    id_match INTEGER NOT NULL,
    id_temps_point INTEGER,
    id_joueur_gagnant INTEGER,
    id_type_point INTEGER,
    numero_jeu INTEGER,
    numero_point INTEGER,
    zone_court VARCHAR(50),
    service_joueur INTEGER,
    duree_point INTEGER, -- en secondes
    coup_gagnant VARCHAR(100),
    erreur_adverse VARCHAR(100),
    categorie_point VARCHAR(50),
    efficace BOOLEAN,
    point_uid VARCHAR(100) UNIQUE,
    FOREIGN KEY (id_match) REFERENCES fait_matchs(id_match) ON DELETE CASCADE,
    FOREIGN KEY (id_temps_point) REFERENCES dim_temps(id_temps) ON DELETE SET NULL,
    FOREIGN KEY (id_joueur_gagnant) REFERENCES dim_joueur(id_joueur) ON DELETE SET NULL,
    FOREIGN KEY (id_type_point) REFERENCES dim_type_point(id_type_point) ON DELETE SET NULL,
    CONSTRAINT chk_numero_jeu CHECK (numero_jeu IS NULL OR numero_jeu > 0),
    CONSTRAINT chk_numero_point CHECK (numero_point IS NULL OR numero_point > 0),
    CONSTRAINT chk_duree_point CHECK (duree_point IS NULL OR duree_point > 0)
);

CREATE INDEX idx_fait_points_match ON fait_points(id_match);
CREATE INDEX idx_fait_points_joueur ON fait_points(id_joueur_gagnant);
CREATE INDEX idx_fait_points_type ON fait_points(id_type_point);
CREATE INDEX idx_fait_points_uid ON fait_points(point_uid);

-- =====================================================
-- VUES POUR FACILITER LES REQUÊTES ANALYTIQUES
-- =====================================================

-- Vue: Statistiques des joueurs
CREATE OR REPLACE VIEW v_stats_joueurs AS
SELECT 
    j.id_joueur,
    j.nom || ' ' || j.prenom AS joueur_complet,
    j.age,
    j.classement,
    j.genre,
    COUNT(DISTINCT m.id_match) AS total_matchs,
    COUNT(DISTINCT CASE WHEN e1.joueur1_id = j.id_joueur OR e1.joueur2_id = j.id_joueur THEN m.id_match END) AS matchs_equipe1,
    COUNT(DISTINCT CASE WHEN e2.joueur1_id = j.id_joueur OR e2.joueur2_id = j.id_joueur THEN m.id_match END) AS matchs_equipe2,
    SUM(CASE WHEN (e1.id_equipe = m.gagnant AND (e1.joueur1_id = j.id_joueur OR e1.joueur2_id = j.id_joueur)) 
             OR (e2.id_equipe = m.gagnant AND (e2.joueur1_id = j.id_joueur OR e2.joueur2_id = j.id_joueur)) 
        THEN 1 ELSE 0 END) AS victoires,
    ROUND(AVG(m.duree_min), 2) AS duree_moyenne_matchs
FROM dim_joueur j
LEFT JOIN dim_equipe e1 ON e1.joueur1_id = j.id_joueur OR e1.joueur2_id = j.id_joueur
LEFT JOIN dim_equipe e2 ON e2.joueur1_id = j.id_joueur OR e2.joueur2_id = j.id_joueur
LEFT JOIN fait_matchs m ON m.id_equipe1 = e1.id_equipe OR m.id_equipe2 = e2.id_equipe
GROUP BY j.id_joueur, j.nom, j.prenom, j.age, j.classement, j.genre;

-- Vue: Statistiques des tournois
CREATE OR REPLACE VIEW v_stats_tournois AS
SELECT 
    t.id_tournoi,
    t.nom AS tournoi,
    t.niveau,
    t.surface,
    t.ville,
    t.pays,
    COUNT(DISTINCT m.id_match) AS nombre_matchs,
    COUNT(DISTINCT m.id_equipe1) + COUNT(DISTINCT m.id_equipe2) AS nombre_equipes,
    ROUND(AVG(m.duree_min), 2) AS duree_moyenne_matchs,
    MIN(t.date_debut) AS date_debut,
    MAX(t.date_fin) AS date_fin
FROM dim_tournoi t
LEFT JOIN fait_matchs m ON m.id_tournoi = t.id_tournoi
GROUP BY t.id_tournoi, t.nom, t.niveau, t.surface, t.ville, t.pays;

-- =====================================================
-- COMMENTAIRES SUR LES TABLES
-- =====================================================

COMMENT ON TABLE dim_temps IS 'Dimension temporelle pour l analyse des matchs et tournois';
COMMENT ON TABLE dim_joueur IS 'Dimension des joueurs de padel';
COMMENT ON TABLE dim_tournoi IS 'Dimension des tournois';
COMMENT ON TABLE dim_equipe IS 'Dimension des équipes (paires de joueurs)';
COMMENT ON TABLE dim_arbitre IS 'Dimension des arbitres';
COMMENT ON TABLE dim_type_point IS 'Dimension des types de points';
COMMENT ON TABLE fait_matchs IS 'Table de faits principale pour les matchs';
COMMENT ON TABLE fait_points IS 'Table de faits pour l analyse détaillée des points';

-- =====================================================
-- FIN DU SCRIPT
-- =====================================================

