-- Un acompte déduit d'une facture ensuite annulée par un avoir redevient déductible ;
-- la ligne reste (historique de la facture annulée), marquée « libérée ».
CREATE TABLE acomptes_deduits_neuve (
    facture_id INTEGER NOT NULL REFERENCES factures(id),
    acompte_id INTEGER NOT NULL REFERENCES factures(id),
    libere INTEGER NOT NULL DEFAULT 0
);
INSERT INTO acomptes_deduits_neuve (facture_id, acompte_id) SELECT facture_id, acompte_id FROM acomptes_deduits;
DROP TRIGGER acomptes_figes;
DROP TABLE acomptes_deduits;
ALTER TABLE acomptes_deduits_neuve RENAME TO acomptes_deduits;
CREATE UNIQUE INDEX acompte_deduit_une_fois ON acomptes_deduits (acompte_id) WHERE libere = 0;

CREATE TRIGGER acomptes_figes BEFORE INSERT ON acomptes_deduits
WHEN (SELECT statut FROM factures WHERE id = NEW.facture_id) = 'validee'
BEGIN SELECT RAISE(ABORT, 'Facture validée : ses acomptes ne bougent plus'); END;

CREATE TRIGGER acomptes_insupprimables BEFORE DELETE ON acomptes_deduits
WHEN (SELECT statut FROM factures WHERE id = OLD.facture_id) = 'validee'
BEGIN SELECT RAISE(ABORT, 'Facture validée : ses acomptes ne bougent plus'); END;

CREATE TRIGGER acomptes_liberation_seule BEFORE UPDATE ON acomptes_deduits
WHEN (SELECT statut FROM factures WHERE id = OLD.facture_id) = 'validee'
 AND NOT (OLD.libere = 0 AND NEW.libere = 1 AND NEW.facture_id = OLD.facture_id AND NEW.acompte_id = OLD.acompte_id
          AND EXISTS (SELECT 1 FROM factures WHERE avoir_de = OLD.facture_id AND statut = 'validee'))
BEGIN SELECT RAISE(ABORT, 'Seule l''annulation de la facture libère ses acomptes'); END;
