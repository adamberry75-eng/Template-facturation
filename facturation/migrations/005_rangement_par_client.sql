-- Rangement final du NAS, décidé avec Adam le 2026-11-30 : Comptabilité/Factures/<Client>/, à plat,
-- le nom de chaque fichier commençant par la date de la facture (AAAA-MM-JJ).
UPDATE association SET dossier_rangement = '/Volumes/Oumami_Records/Comptabilité/Factures'
 WHERE dossier_rangement = '/Volumes/Oumami_Records/Comptabilité/Factures/Envoyées';
