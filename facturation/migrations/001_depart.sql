CREATE TABLE association (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    nom TEXT, adresse TEXT, code_postal TEXT, ville TEXT,
    siret TEXT, siren TEXT, naf TEXT, rna TEXT,
    contact TEXT, telephone TEXT, iban TEXT, bic TEXT,
    delai_jours INTEGER NOT NULL DEFAULT 30,
    mention_tva TEXT NOT NULL DEFAULT 'franchise' CHECK (mention_tva IN ('franchise', 'non_assujettie')),
    dossier_rangement TEXT, page_vault TEXT,
    premier_numero_json TEXT NOT NULL DEFAULT '{}'
);
INSERT INTO association (id) VALUES (1);

CREATE TABLE clients (
    id INTEGER PRIMARY KEY,
    nom TEXT NOT NULL,
    adresse TEXT, code_postal TEXT, ville TEXT,
    siren TEXT, rna TEXT
);

CREATE TABLE factures (
    id INTEGER PRIMARY KEY,
    numero TEXT UNIQUE,
    sorte TEXT NOT NULL CHECK (sorte IN ('facture', 'acompte', 'avoir')),
    rang_acompte INTEGER,
    prestation TEXT,
    client_id INTEGER NOT NULL REFERENCES clients(id),
    date_facture TEXT, echeance TEXT, echeance_choisie TEXT,
    statut TEXT NOT NULL DEFAULT 'brouillon' CHECK (statut IN ('brouillon', 'validee')),
    avoir_de INTEGER REFERENCES factures(id),
    paye_le TEXT,
    piece_chemin TEXT, pdf_chemin TEXT,
    jeton TEXT NOT NULL UNIQUE
);

CREATE TABLE lignes (
    id INTEGER PRIMARY KEY,
    facture_id INTEGER NOT NULL REFERENCES factures(id),
    libelle TEXT NOT NULL,
    date_prestation TEXT,
    montant_centimes INTEGER NOT NULL
);

CREATE TABLE acomptes_deduits (
    facture_id INTEGER NOT NULL REFERENCES factures(id),
    acompte_id INTEGER NOT NULL UNIQUE REFERENCES factures(id)
);

-- Dernier numéro attribué par année : avance dans la même transaction que la validation.
CREATE TABLE compteurs (
    annee INTEGER PRIMARY KEY,
    dernier INTEGER NOT NULL
);
