from facturation.numeros import prochain_numero, reserver_numero


def _reserver(cx, annee):
    cx.execute("BEGIN IMMEDIATE")
    n = reserver_numero(cx, annee)
    cx.execute("COMMIT")
    return n


def test_premier_numero_de_l_annee(cx):
    assert prochain_numero(cx, 2026) == "2026-001"


def test_suite_de_la_serie(cx):
    _reserver(cx, 2026)
    _reserver(cx, 2026)
    assert prochain_numero(cx, 2026) == "2026-003"


def test_premier_numero_regle(cx):
    cx.execute("UPDATE association SET premier_numero_json='{\"2026\": 7}' WHERE id=1")
    assert _reserver(cx, 2026) == "2026-007"
    assert _reserver(cx, 2026) == "2026-008"


def test_nouvelle_annee_repart_a_un(cx):
    cx.execute("INSERT INTO clients(nom) VALUES ('z0ne')")
    cx.execute("INSERT INTO factures(numero, sorte, client_id, statut, jeton) VALUES ('2026-012','facture',1,'validee','j')")
    assert prochain_numero(cx, 2027) == "2027-001"
