from pathlib import Path

from facturation.base import ouvrir

MIGRATIONS = Path(__file__).parent.parent / "facturation" / "migrations"


def test_ouvrir_applique_les_migrations_une_seule_fois(tmp_path):
    chemin = tmp_path / "f.db"
    ouvrir(chemin).close()
    cx = ouvrir(chemin)
    n = cx.execute("SELECT count(*) FROM migrations").fetchone()[0]
    assert n == len(list(MIGRATIONS.glob("*.sql")))


def test_tables_presentes(cx):
    noms = {r[0] for r in cx.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"association", "clients", "factures", "lignes", "acomptes_deduits"} <= noms
