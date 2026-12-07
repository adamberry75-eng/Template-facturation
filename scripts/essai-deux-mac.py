"""Essai à deux Mac simulés : l'« iMac » (port 5191) et le « MacBook » (port 5192), un faux NAS commun.

    uv run python scripts/essai-deux-mac.py [dossier]

Tout vit dans un dossier temporaire (ou celui donné) : deux bases, un dossier « NAS/Comptabilité/Factures »,
un faux vault. Pour simuler un NAS qui ne répond pas, renommer « NAS/Comptabilité » ; le remettre ensuite.
Les vraies données d'Adam ne sont jamais touchées.
"""
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from werkzeug.serving import make_server  # noqa: E402

from facturation.app import creer_app  # noqa: E402
from facturation.premier_lancement import pre_remplir  # noqa: E402

racine = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix="essai-deux-mac-"))
factures = racine / "NAS" / "Comptabilité" / "Factures"
factures.mkdir(parents=True, exist_ok=True)
(racine / "vault").mkdir(exist_ok=True)


def un_mac(nom: str):
    app = creer_app(racine / nom / "facturation.db", dossier_pieces=racine / nom / "pieces", machine=nom,
                    delai_synchro=0)
    cx = app.config["CX"]
    pre_remplir(cx)
    cx.execute("UPDATE association SET dossier_rangement = ?, page_vault = ?, iban = 'FR76 ESSAI', bic = 'ESSAIFRPP'",
               (str(factures), str(racine / "vault" / "factures.md")))
    return app


imac = un_mac("iMac")
imac.test_client().get("/")  # l'iMac pose sa base sur le NAS le premier, comme dans la vraie vie
macbook = un_mac("MacBook")
print(f"Essai dans {racine}\n  iMac    : http://localhost:5191\n  MacBook : http://localhost:5192", flush=True)
serveurs = [make_server("127.0.0.1", 5191, imac, threaded=False), make_server("127.0.0.1", 5192, macbook, threaded=False)]
threading.Thread(target=serveurs[0].serve_forever, daemon=True).start()
serveurs[1].serve_forever()
