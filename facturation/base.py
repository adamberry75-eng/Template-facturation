"""Ouverture de la base et application des migrations versionnées."""
import sqlite3
from pathlib import Path

MIGRATIONS = Path(__file__).parent / "migrations"


def ouvrir(chemin: Path) -> sqlite3.Connection:
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    cx = sqlite3.connect(chemin, isolation_level=None, check_same_thread=False)
    cx.row_factory = sqlite3.Row
    cx.execute("PRAGMA foreign_keys = ON")
    migrer(cx)
    return cx


def connues() -> set[str]:
    return {f.stem for f in MIGRATIONS.glob("*.sql")}


def migrer(cx: sqlite3.Connection) -> None:
    cx.execute("CREATE TABLE IF NOT EXISTS migrations (version TEXT PRIMARY KEY)")
    faites = {r[0] for r in cx.execute("SELECT version FROM migrations")}
    for fichier in sorted(MIGRATIONS.glob("*.sql")):
        if fichier.stem in faites:
            continue
        cx.executescript("BEGIN;" + fichier.read_text(encoding="utf-8")
                         + f";INSERT INTO migrations VALUES ('{fichier.stem}');COMMIT;")
