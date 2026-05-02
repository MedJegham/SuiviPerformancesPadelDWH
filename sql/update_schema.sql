-- Script pour mettre à jour le schéma existant
-- Supprimer et recréer les contraintes avec les nouvelles valeurs

-- Supprimer les contraintes existantes
ALTER TABLE dim_tournoi DROP CONSTRAINT IF EXISTS chk_niveau;
ALTER TABLE dim_tournoi DROP CONSTRAINT IF EXISTS chk_surface;

-- Recréer les contraintes avec les nouvelles valeurs
ALTER TABLE dim_tournoi 
ADD CONSTRAINT chk_niveau CHECK (niveau IS NULL OR niveau IN ('Amateur', 'Semi-professionnel', 'Professionnel', 'International'));

ALTER TABLE dim_tournoi 
ADD CONSTRAINT chk_surface CHECK (surface IS NULL OR surface IN ('Gazon', 'Terre battue', 'Dur', 'Synthetique', 'Artificial Grass', 'Cement', 'Sand', 'Clay'));

