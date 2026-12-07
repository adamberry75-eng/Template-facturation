-- Le tampon de la synchronisation entre les deux Mac (voir facturation/synchro.py).
CREATE TABLE synchro (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    jeton TEXT,
    a_envoyer INTEGER NOT NULL DEFAULT 0,
    par TEXT, change_le TEXT, verifie_le TEXT
);
-- Une base qui a déjà validé des factures est celle de l'iMac : l'ancienne copie du NAS, sans tampon, est la même
-- qu'elle (même tampon « avant-synchro »). Une base neuve n'a pas de tampon : elle reprendra celle du NAS.
INSERT INTO synchro (id, jeton, a_envoyer)
SELECT 1,
       CASE WHEN EXISTS (SELECT 1 FROM factures WHERE statut = 'validee') THEN 'avant-synchro' END,
       EXISTS (SELECT 1 FROM factures WHERE statut = 'validee');
