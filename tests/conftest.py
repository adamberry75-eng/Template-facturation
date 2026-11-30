import pytest

from facturation.base import ouvrir


@pytest.fixture
def cx(tmp_path):
    cx = ouvrir(tmp_path / "test.db")
    cx.execute("UPDATE association SET nom='Oumami Records', adresse='21 rue de la Santé', code_postal='94120', "
               "ville='Fontenay-sous-Bois', siret='91952345600011', siren='919523456', naf='9001Z', "
               "rna='W942011604', iban='FR76 0000 0000 0000 0000 0000 000', bic='TESTFRPP' WHERE id=1")
    return cx
