-- Une facture validée ne se modifie plus et ne se supprime plus ; seuls paye_le et pdf_chemin bougent encore.
CREATE TRIGGER facture_validee_figee BEFORE UPDATE OF
    numero, sorte, rang_acompte, prestation, client_id, date_facture, echeance,
    echeance_choisie, statut, avoir_de, piece_chemin, jeton ON factures
WHEN OLD.statut = 'validee'
BEGIN SELECT RAISE(ABORT, 'Facture validée : elle ne se modifie plus'); END;

CREATE TRIGGER facture_validee_insupprimable BEFORE DELETE ON factures
WHEN OLD.statut = 'validee'
BEGIN SELECT RAISE(ABORT, 'Facture validée : elle ne se supprime plus'); END;

CREATE TRIGGER lignes_figees_maj BEFORE UPDATE ON lignes
WHEN (SELECT statut FROM factures WHERE id = OLD.facture_id) = 'validee'
BEGIN SELECT RAISE(ABORT, 'Facture validée : ses lignes ne bougent plus'); END;

CREATE TRIGGER lignes_figees_sup BEFORE DELETE ON lignes
WHEN (SELECT statut FROM factures WHERE id = OLD.facture_id) = 'validee'
BEGIN SELECT RAISE(ABORT, 'Facture validée : ses lignes ne bougent plus'); END;

CREATE TRIGGER lignes_figees_ajout BEFORE INSERT ON lignes
WHEN (SELECT statut FROM factures WHERE id = NEW.facture_id) = 'validee'
BEGIN SELECT RAISE(ABORT, 'Facture validée : ses lignes ne bougent plus'); END;

CREATE TRIGGER acomptes_figes BEFORE INSERT ON acomptes_deduits
WHEN (SELECT statut FROM factures WHERE id = NEW.facture_id) = 'validee'
BEGIN SELECT RAISE(ABORT, 'Facture validée : ses acomptes ne bougent plus'); END;
