"""La facture imprimée : un gabarit HTML, transformé en PDF par Chrome sans fenêtre."""
import sqlite3
import subprocess
import tempfile
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from facturation.donnees import date_fr, facture_complete
from facturation.montants import afficher_montant

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
GABARITS = Path(__file__).parent / "gabarits"

_env = Environment(loader=FileSystemLoader(GABARITS), autoescape=select_autoescape(["html"]))
_env.filters["euros"] = afficher_montant
_env.filters["date_fr"] = date_fr


def rendre_html(cx: sqlite3.Connection, facture_id: int, aujourd_hui: date | None = None) -> str:
    return _env.get_template("facture.html").render(**facture_complete(cx, facture_id, aujourd_hui))


def imprimer_pdf(html: str, sortie: Path) -> None:
    sortie = Path(sortie)
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "facture.html"
        page.write_text(html, encoding="utf-8")
        temporaire = Path(tmp) / "facture.pdf"
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                        f"--user-data-dir={tmp}/profil", f"--print-to-pdf={temporaire}", page.as_uri()],
                       check=True, capture_output=True, timeout=60)
        if not temporaire.exists():
            raise OSError("Chrome n'a pas produit le PDF")
        sortie.write_bytes(temporaire.read_bytes())
