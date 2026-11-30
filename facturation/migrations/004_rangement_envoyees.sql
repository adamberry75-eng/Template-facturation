-- Rangement décidé avec Adam le 2026-11-30 (séance « Rangement clair du NAS ») :
-- Comptabilité/Factures/Envoyées/<Client>/<AAAA>/, et le dossier du client « À Facettes - ADCEP ».
UPDATE association SET dossier_rangement = '/Volumes/Oumami_Records/Comptabilité/Factures/Envoyées'
 WHERE dossier_rangement = '/Volumes/Oumami_Records/Comptabilité/Factures';
UPDATE clients SET nom = 'À Facettes - ADCEP' WHERE nom = 'Association À Facettes – ADCEP';
