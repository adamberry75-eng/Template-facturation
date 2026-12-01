"""La facture imprimée : un gabarit HTML, transformé en PDF par Chrome sans fenêtre."""
import base64
import sqlite3
import subprocess
import tempfile
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from facturation.donnees import date_fr, facture_complete
from facturation.montants import afficher_montant

POLICE = base64.b64encode((Path(__file__).parent / "static" / "polices" / "inter-latin.woff2").read_bytes()).decode()
LOGO = "data:image/png;base64," + base64.b64encode(
    (Path(__file__).parent / "static" / "logo-oumami-texte.png").read_bytes()).decode()

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
GABARITS = Path(__file__).parent / "gabarits"

_env = Environment(loader=FileSystemLoader(GABARITS), autoescape=select_autoescape(["html"]))
_env.filters["euros"] = afficher_montant
_env.filters["date_fr"] = date_fr


def en_groupes(numero):
    """SIREN « 919 523 456 », SIRET « 919 523 456 00011 », comme sur la planche validée."""
    chiffres = (numero or "").replace(" ", "")
    if not chiffres.isdigit() or len(chiffres) not in (9, 14):
        return numero or ""
    return " ".join([chiffres[0:3], chiffres[3:6], chiffres[6:9]] + ([chiffres[9:]] if len(chiffres) == 14 else []))


_env.filters["groupes"] = en_groupes


def rendre_html(cx: sqlite3.Connection, facture_id: int, aujourd_hui: date | None = None) -> str:
    return _env.get_template("facture.html").render(**facture_complete(cx, facture_id, aujourd_hui), logo=LOGO,
                                                      police=POLICE)


class PdfImpossible(Exception):
    """Chrome n'a pas pu fabriquer le PDF (absent, en panne ou trop lent)."""


def imprimer_pdf(html: str, sortie: Path) -> None:
    sortie = Path(sortie)
    if not Path(CHROME).exists():
        raise PdfImpossible("Google Chrome est introuvable")
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "facture.html"
        page.write_text(html, encoding="utf-8")
        temporaire = Path(tmp) / "facture.pdf"
        try:
            subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                            f"--user-data-dir={tmp}/profil", f"--print-to-pdf={temporaire}", page.as_uri()],
                           check=True, capture_output=True, timeout=60)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            raise PdfImpossible(f"Chrome a échoué : {e}") from e
        if not temporaire.exists():
            raise PdfImpossible("Chrome n'a pas produit le PDF")
        sortie.write_bytes(temporaire.read_bytes())
