import pytest

from facturation.montants import afficher_montant, lire_montant


@pytest.mark.parametrize("texte,attendu", [("81,30", 8130), ("81.30", 8130), ("81,3", 8130),
                                            ("1 234,56", 123456), ("1 234,56", 123456), ("191", 19100)])
def test_lire_montant(texte, attendu):
    assert lire_montant(texte) == attendu


@pytest.mark.parametrize("texte", ["", "abc", "-5", "1,234", "0"])
def test_lire_montant_refuse(texte):
    with pytest.raises(ValueError):
        lire_montant(texte)


def test_afficher_montant():
    assert afficher_montant(16289) == "162,89 €"
    assert afficher_montant(123456) == "1 234,56 €"
    assert afficher_montant(-8130) == "−81,30 €"
