-- =====================================================
-- Script pour insérer les données de référence
-- =====================================================

-- Insérer les types de points de référence
INSERT INTO dim_type_point (type_point, categorie_point, description) VALUES
('Service Ace', 'Service', 'Point gagné directement au service sans que l adversaire touche la balle'),
('Service Gagnant', 'Service', 'Point gagné grâce à un service efficace'),
('Rally Gagnant', 'Attaque', 'Point gagné pendant un échange (rally)'),
('Smash Gagnant', 'Attaque', 'Point gagné par un smash efficace'),
('Bandeja Gagnante', 'Attaque', 'Point gagné par une bandeja efficace'),
('Erreur Adverse', 'Erreur', 'Point gagné par erreur de l adversaire'),
('Double Faute', 'Erreur', 'Deux fautes de service consécutives'),
('Faute de Service', 'Erreur', 'Service invalide'),
('Let', 'Service', 'Service touchant le filet mais valide (à rejouer)'),
('Coup Gagnant', 'Attaque', 'Coup gagnant non spécifié')
ON CONFLICT (type_point) DO NOTHING;

-- Insérer quelques arbitres de référence (si nécessaire)
-- Les arbitres seront normalement chargés depuis les fichiers CSV via l ETL

-- =====================================================
-- FIN DU SCRIPT
-- =====================================================

