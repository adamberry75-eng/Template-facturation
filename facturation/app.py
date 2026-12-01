"""Les écrans de l'app de facturation."""
import json
import os
import threading
import uuid
from datetime import date
from pathlib import Path
from typing import Callable

from flask import Flask, abort, flash, jsonify, redirect, render_template, request, send_file, url_for

from facturation import regles
from facturation.base import ouvrir
from facturation.donnees import LIBELLES_ETAT, date_fr, facture_complete
from facturation.montants import afficher_montant, lire_montant
from facturation.pdf import PdfImpossible, rendre_html
from facturation.rangement import ranger
from facturation.sauvegarde import sauvegarder
from facturation.vault import ecrire_page_vault

SUPPORT = Path.home() / "Library" / "Application Support" / "Oumami Facturation"

# Listes fermées : ce que chaque page de réglages a le droit d'écrire.
CHAMPS_ASSOCIATION = ("nom", "adresse", "code_postal", "ville", "siret", "siren", "naf", "rna", "contact",
                      "telephone", "iban", "bic", "delai_jours", "mention_tva", "dossier_rangement", "page_vault")
CHAMPS_CLIENT = ("nom", "adresse", "code_postal", "ville", "siren", "rna")

FILTRES = (("", "Toutes"), ("a_payer", "À payer"), ("en_retard", "En retard"), ("payee", "Payées"),
           ("brouillon", "Brouillons"))


def creer_app(chemin_db: Path | None = None, aujourd_hui: Callable[[], date] = date.today,
              dossier_pieces: Path | None = None) -> Flask:
    app = Flask(__name__, template_folder="gabarits")
    app.secret_key = os.environ.get("FACTURATION_SECRET", uuid.uuid4().hex)
    cx = ouvrir(chemin_db or SUPPORT / "facturation.db")
    pieces = Path(dossier_pieces or SUPPORT / "pieces")
    app.config["CX"] = cx
    # Une seule connexion SQLite pour toute l'app : une requête à la fois, sinon les lectures se mélangent.
    verrou = threading.Lock()

    @app.before_request
    def prendre_verrou():
        if request.method == "POST":
            origine = request.headers.get("Origin") or request.headers.get("Referer") or ""
            if origine and not origine.startswith(("http://localhost", "http://127.0.0.1")):
                abort(403)
        verrou.acquire()

    @app.teardown_request
    def rendre_verrou(_erreur):
        if verrou.locked():
            verrou.release()
    app.jinja_env.filters["euros"] = afficher_montant
    app.jinja_env.filters["date_fr"] = date_fr

    def facture_ou_404(facture_id: int):
        return cx.execute("SELECT * FROM factures WHERE id = ?", (facture_id,)).fetchone() or abort(404)

    def asso():
        return cx.execute("SELECT * FROM association WHERE id = 1").fetchone()

    def premier_numero(annee: int) -> str:
        return str(json.loads(asso()["premier_numero_json"]).get(str(annee), ""))

    def mettre_a_jour_vault() -> bool:
        # Chaque changement qui touche le suivi réécrit la page du vault et sauvegarde la base sur le NAS.
        if asso()["dossier_rangement"]:
            sauvegarder(cx, Path(asso()["dossier_rangement"]), aujourd_hui())
        page = asso()["page_vault"]
        return bool(page) and ecrire_page_vault(cx, Path(page), aujourd_hui())

    def ranger_puis_vault(facture_id: int) -> None:
        racine = asso()["dossier_rangement"]
        if not racine:
            raise OSError("Aucun dossier de rangement réglé")
        ranger(cx, facture_id, Path(racine))

    @app.context_processor
    def partout():
        return {"asso": asso(), "LIBELLES_ETAT": LIBELLES_ETAT}

    # ---- La liste ---------------------------------------------------------------------------

    @app.get("/")
    def liste():
        jour = aujourd_hui()
        filtre_etat = request.args.get("etat", "")
        filtre_client = request.args.get("client", "")
        lignes = []
        for (fid,) in cx.execute("SELECT id FROM factures ORDER BY statut = 'validee', numero DESC, id DESC"):
            d = facture_complete(cx, fid, jour)
            if filtre_etat and d["etat"] != filtre_etat:
                continue
            if filtre_client and str(d["f"]["client_id"]) != filtre_client:
                continue
            lignes.append(d)
        total = cx.execute("SELECT count(*) FROM factures").fetchone()[0]
        clients = cx.execute("SELECT * FROM clients ORDER BY nom").fetchall()
        en_retard = sum(regles.totaux(cx, fid)["a_payer"] for (fid,) in cx.execute(
            "SELECT id FROM factures WHERE statut = 'validee' AND sorte != 'avoir'").fetchall()
            if regles.etat(cx, fid, jour) == "en_retard")
        return render_template("liste.html", lignes=lignes, total=total, du=regles.total_du(cx, jour), en_retard=en_retard,
                               filtres=FILTRES, filtre_etat=filtre_etat, filtre_client=filtre_client,
                               clients=clients, aujourd_hui=jour.isoformat())

    # ---- Créer et corriger un brouillon -------------------------------------------------------

    def formulaire(facture_id: int | None):
        f = request.form
        erreurs = []
        client_id = f.get("client_id", type=int)
        sorte = f.get("sorte", "facture")
        if sorte not in ("facture", "acompte"):
            sorte = "facture"
        if not client_id:
            erreurs.append("Choisis un client.")
        lignes, saisies = [], []
        for libelle, quand, montant in zip(f.getlist("libelle"), f.getlist("date_prestation"), f.getlist("montant")):
            if not libelle.strip() and not montant.strip():
                continue
            saisies.append((libelle.strip(), quand or None, montant.strip()))
            nom = f"ligne « {libelle.strip() or 'sans libellé'} »"
            if not montant.strip():
                erreurs.append(f"Montant manquant ({nom}).")
                continue
            try:
                lignes.append((libelle.strip(), quand or None, lire_montant(montant)))
            except ValueError as e:
                erreurs.append(f"{e} ({nom}).")
        acomptes = [int(a) for a in f.getlist("acomptes")]
        echeance = f.get("echeance_choisie") or None
        if echeance:
            try:
                date.fromisoformat(echeance)
            except ValueError:
                erreurs.append(f"Échéance illisible : « {echeance} ».")
                echeance = None
        return erreurs, {"client_id": client_id, "sorte": sorte, "lignes": lignes, "saisies": saisies,
                         "acomptes": acomptes,
                         "prestation": f.get("prestation", "").strip() or None,
                         "echeance_choisie": echeance, "jeton": f.get("jeton") or uuid.uuid4().hex}

    def enregistrer_brouillon(facture_id: int | None, v: dict) -> int:
        cx.execute("BEGIN IMMEDIATE")
        try:
            facture_id = _enregistrer_brouillon(facture_id, v)
            cx.execute("COMMIT")
        except BaseException:
            cx.execute("ROLLBACK")
            raise
        return facture_id

    def _enregistrer_brouillon(facture_id: int | None, v: dict) -> int:
        rang = None
        if facture_id is None:
            facture_id = cx.execute(
                "INSERT INTO factures(sorte, client_id, jeton) VALUES (?, ?, ?)",
                (v["sorte"], v["client_id"], v["jeton"])).lastrowid
        cx.execute("UPDATE factures SET sorte = ?, client_id = ?, rang_acompte = ?, prestation = ?, "
                   "echeance_choisie = ? WHERE id = ? AND statut = 'brouillon'",
                   (v["sorte"], v["client_id"], rang, v["prestation"], v["echeance_choisie"], facture_id))
        cx.execute("DELETE FROM lignes WHERE facture_id = ?", (facture_id,))
        for libelle, quand, montant in v["lignes"]:
            cx.execute("INSERT INTO lignes(facture_id, libelle, date_prestation, montant_centimes) "
                       "VALUES (?, ?, ?, ?)", (facture_id, libelle, quand, montant))
        regles.deduire_acomptes(cx, facture_id, v["acomptes"] if v["sorte"] == "facture" else [])
        piece = request.files.get("piece")
        if piece and piece.filename:
            pieces.mkdir(parents=True, exist_ok=True)
            chemin = pieces / f"{facture_id}-{uuid.uuid4().hex[:6]}{Path(piece.filename).suffix.lower()}"
            piece.save(chemin)
            cx.execute("UPDATE factures SET piece_chemin = ? WHERE id = ?", (str(chemin), facture_id))
        return facture_id

    def ecran_formulaire(facture_id: int | None, erreurs=(), valeurs=None):
        clients = cx.execute("SELECT * FROM clients ORDER BY nom").fetchall()
        acomptes = cx.execute(
            "SELECT f.*, (SELECT SUM(montant_centimes) FROM lignes WHERE facture_id = f.id) AS montant "
            "FROM factures f WHERE f.sorte = 'acompte' AND f.statut = 'validee' "
            "AND f.id NOT IN (SELECT acompte_id FROM acomptes_deduits WHERE libere = 0 AND facture_id != ?) "
            "AND NOT EXISTS (SELECT 1 FROM factures v WHERE v.avoir_de = f.id AND v.statut = 'validee') "
            "ORDER BY f.numero", (facture_id or 0,)).fetchall()
        if valeurs is None and facture_id:
            f = cx.execute("SELECT * FROM factures WHERE id = ?", (facture_id,)).fetchone()
            valeurs = {
                "client_id": f["client_id"], "sorte": f["sorte"], "prestation": f["prestation"],
                "echeance_choisie": f["echeance_choisie"],
                "saisies": [(l["libelle"], l["date_prestation"],
                             afficher_montant(l["montant_centimes"]).replace("\u00a0€", "").replace("\u202f", ""))
                            for l in cx.execute("SELECT * FROM lignes WHERE facture_id = ? ORDER BY id", (facture_id,))],
                "acomptes": [r[0] for r in cx.execute(
                    "SELECT acompte_id FROM acomptes_deduits WHERE facture_id = ? AND libere = 0", (facture_id,))],
                "piece": f["piece_chemin"],
            }
        valeurs = valeurs or {"client_id": request.args.get("client", type=int), "sorte": "facture",
                              "saisies": [], "acomptes": []}
        jeton = (valeurs or {}).get("jeton") or uuid.uuid4().hex
        return render_template("nouvelle.html", facture_id=facture_id, clients=clients, acomptes=acomptes,
                               erreurs=erreurs, v=valeurs, delai=asso()["delai_jours"], jeton=jeton)

    @app.route("/nouvelle", methods=["GET", "POST"])
    def nouvelle():
        if request.method == "GET":
            return ecran_formulaire(None)
        deja = cx.execute("SELECT id FROM factures WHERE jeton = ?", (request.form.get("jeton", ""),)).fetchone()
        if deja:  # le même formulaire envoyé deux fois
            return redirect(url_for("apercu", facture_id=deja["id"]))
        erreurs, v = formulaire(None)
        if erreurs:
            return ecran_formulaire(None, erreurs, v)
        try:
            fid = enregistrer_brouillon(None, v)
        except ValueError as e:
            return ecran_formulaire(None, [str(e)], v)
        return redirect(url_for("apercu", facture_id=fid))

    @app.route("/factures/<int:facture_id>/modifier", methods=["GET", "POST"])
    def modifier(facture_id):
        f = cx.execute("SELECT statut FROM factures WHERE id = ?", (facture_id,)).fetchone() or abort(404)
        if f["statut"] != "brouillon":
            flash("Cette facture est validée : elle ne se modifie plus. Pour la corriger, annule-la par un avoir.")
            return redirect(url_for("liste"))
        if request.method == "GET":
            return ecran_formulaire(facture_id)
        erreurs, v = formulaire(facture_id)
        if erreurs:
            return ecran_formulaire(facture_id, erreurs, v)
        try:
            enregistrer_brouillon(facture_id, v)
        except ValueError as e:
            return ecran_formulaire(facture_id, [str(e)], v)
        return redirect(url_for("apercu", facture_id=facture_id))

    @app.post("/factures/<int:facture_id>/supprimer")
    def supprimer_brouillon(facture_id):
        f = cx.execute("SELECT statut FROM factures WHERE id = ?", (facture_id,)).fetchone()
        if f is None or f["statut"] != "brouillon":
            flash("Cette facture est validée : elle ne se supprime pas. Pour l'annuler, crée un avoir.")
            return redirect(url_for("liste"))
        cx.execute("BEGIN IMMEDIATE")
        cx.execute("DELETE FROM acomptes_deduits WHERE facture_id = ?", (facture_id,))
        cx.execute("DELETE FROM lignes WHERE facture_id = ?", (facture_id,))
        cx.execute("DELETE FROM factures WHERE id = ? AND statut = 'brouillon'", (facture_id,))
        cx.execute("COMMIT")
        flash("Brouillon supprimé.")
        return redirect(url_for("liste"))

    # ---- Aperçu, validation -------------------------------------------------------------------

    @app.get("/factures/<int:facture_id>/apercu")
    def apercu(facture_id):
        facture_ou_404(facture_id)
        d = facture_complete(cx, facture_id, aujourd_hui())
        manques = regles.champs_manquants(cx, facture_id, aujourd_hui()) if d["f"]["statut"] == "brouillon" else []
        return render_template("apercu.html", d=d, manques=manques, aujourd_hui=aujourd_hui().isoformat(),
                               manque_reglages=any(m.startswith("Réglages") for m in manques))

    @app.get("/factures/<int:facture_id>/facture.html")
    def facture_html(facture_id):
        facture_ou_404(facture_id)
        return rendre_html(cx, facture_id, aujourd_hui())

    @app.post("/factures/<int:facture_id>/valider")
    def valider(facture_id):
        try:
            numero = regles.valider(cx, facture_id, aujourd_hui(), ranger_puis_vault)
        except regles.FactureIncomplete as e:
            flash("Il manque : " + ", ".join(e.manques) + ".")
            return redirect(url_for("apercu", facture_id=facture_id))
        except PdfImpossible:
            flash("Le PDF n'a pas pu être fabriqué : la facture n'est pas validée. Réessaie ; "
                  "si ça recommence, vérifie que Google Chrome s'ouvre normalement.")
            return redirect(url_for("apercu", facture_id=facture_id))
        except OSError:
            flash("Le NAS ne répond pas : la facture n'est pas validée. Vérifie Tailscale, puis réessaie.")
            return redirect(url_for("apercu", facture_id=facture_id))
        if mettre_a_jour_vault():
            flash(f"Facture {numero} validée et rangée.")
        else:
            flash(f"Facture validée. La page du vault n'a pas pu être mise à jour. (Facture {numero}, rangée sur le NAS.)")
        return redirect(url_for("liste"))

    @app.get("/factures/<int:facture_id>/pdf")
    def pdf(facture_id):
        f = cx.execute("SELECT pdf_chemin FROM factures WHERE id = ?", (facture_id,)).fetchone() or abort(404)
        if not f["pdf_chemin"] or not Path(f["pdf_chemin"]).exists():
            flash("Le PDF est introuvable sur le NAS : vérifie Tailscale.")
            return redirect(url_for("liste"))
        return send_file(f["pdf_chemin"], mimetype="application/pdf")

    # ---- Paiement, avoir ----------------------------------------------------------------------

    @app.post("/factures/<int:facture_id>/payee")
    def payee(facture_id):
        facture_ou_404(facture_id)
        quand = request.form.get("paye_le") or aujourd_hui().isoformat()
        try:
            date.fromisoformat(quand)
        except ValueError:
            flash(f"Date de paiement illisible : « {quand} ».")
            return redirect(request.referrer or url_for("liste"))
        if regles.etat(cx, facture_id, aujourd_hui()) not in ("a_payer", "en_retard"):
            flash("Seule une facture à payer peut être notée payée.")
            return redirect(request.referrer or url_for("liste"))
        cx.execute("UPDATE factures SET paye_le = ? WHERE id = ? AND statut = 'validee'", (quand, facture_id))
        mettre_a_jour_vault()
        return redirect(request.referrer or url_for("liste"))

    @app.post("/factures/<int:facture_id>/non_payee")
    def non_payee(facture_id):
        cx.execute("UPDATE factures SET paye_le = NULL WHERE id = ?", (facture_id,))
        mettre_a_jour_vault()
        return redirect(request.referrer or url_for("liste"))

    @app.route("/factures/<int:facture_id>/avoir", methods=["GET", "POST"])
    def avoir(facture_id):
        facture_ou_404(facture_id)
        d = facture_complete(cx, facture_id, aujourd_hui())
        if request.method == "GET":
            return render_template("avoir.html", d=d)
        try:
            if request.form.get("corriger"):
                numero, neuf = regles.corriger(cx, facture_id, aujourd_hui(), ranger_puis_vault)
            else:
                numero, neuf = regles.annuler_par_avoir(cx, facture_id, aujourd_hui(), ranger_puis_vault), None
        except PdfImpossible:
            flash("Le PDF de l'avoir n'a pas pu être fabriqué : l'avoir n'est pas créé. Réessaie.")
            return redirect(url_for("avoir", facture_id=facture_id))
        except OSError:
            flash("Le NAS ne répond pas : l'avoir n'est pas créé. Vérifie Tailscale, puis réessaie.")
            return redirect(url_for("avoir", facture_id=facture_id))
        except ValueError as e:
            flash(str(e))
            return redirect(url_for("liste"))
        mettre_a_jour_vault()
        if neuf:
            flash(f"Avoir {numero} créé : la facture {d['f']['numero']} est annulée. "
                  "Corrige ce brouillon, puis valide-le.")
            return redirect(url_for("modifier", facture_id=neuf))
        flash(f"Avoir {numero} créé : la facture {d['f']['numero']} est annulée.")
        return redirect(url_for("liste"))

    # ---- Réglages et clients : chaque champ s'enregistre quand on le quitte -----------------

    @app.get("/reglages")
    def reglages():
        annee = aujourd_hui().year
        return render_template("reglages.html", annee=annee, premier=premier_numero(annee),
                               mentions=regles.MENTIONS_TVA)

    @app.post("/reglages/champ")
    def reglages_champ():
        donnees = request.get_json(silent=True) or {}
        champ, valeur = donnees.get("champ"), (donnees.get("valeur") or "").strip()
        if champ == "premier_numero":
            if valeur and not valeur.isdigit():
                return jsonify(ok=False, mot="Un nombre entier, sans l'année")
            premiers = json.loads(asso()["premier_numero_json"])
            annee = str(aujourd_hui().year)
            if cx.execute("SELECT 1 FROM factures WHERE numero LIKE ? UNION SELECT 1 FROM compteurs WHERE annee = ?",
                          (f"{annee}-%", int(annee))).fetchone():
                return jsonify(ok=False, mot=f"Des factures {annee} existent déjà : la série ne se décale plus")
            if valeur:
                premiers[annee] = int(valeur)
            else:
                premiers.pop(annee, None)
            cx.execute("UPDATE association SET premier_numero_json = ?", (json.dumps(premiers),))
            return jsonify(ok=True, mot="Enregistré")
        if champ not in CHAMPS_ASSOCIATION:
            return jsonify(ok=False, mot="Ce champ ne se règle pas ici")
        if champ == "delai_jours" and not (valeur.isdigit() and 0 < int(valeur) <= 60):
            return jsonify(ok=False, mot="Entre 1 et 60 jours")
        if champ == "mention_tva" and valeur not in regles.MENTIONS_TVA:
            return jsonify(ok=False, mot="Choix inconnu")
        cx.execute(f"UPDATE association SET {champ} = ? WHERE id = 1", (valeur or None,))
        if champ in ("dossier_rangement", "page_vault") and valeur:
            cible = Path(valeur) if champ == "dossier_rangement" else Path(valeur).parent
            if not cible.is_dir():
                return jsonify(ok=True, mot="Enregistré — mais ce dossier est introuvable pour l'instant")
        return jsonify(ok=True, mot="Enregistré")

    @app.get("/clients")
    def clients():
        tous = cx.execute("SELECT c.*, (SELECT count(*) FROM factures WHERE client_id = c.id) AS nb "
                          "FROM clients c ORDER BY nom").fetchall()
        return render_template("clients.html", clients=tous)

    @app.post("/clients/champ")
    def clients_champ():
        donnees = request.get_json(silent=True) or {}
        champ, valeur = donnees.get("champ"), (donnees.get("valeur") or "").strip()
        if champ not in CHAMPS_CLIENT:
            return jsonify(ok=False, mot="Ce champ ne se règle pas ici")
        if champ == "nom" and not valeur:
            return jsonify(ok=False, mot="Le nom ne peut pas être vide")
        if champ == "siren" and valeur and not (valeur.replace(" ", "").isdigit() and len(valeur.replace(" ", "")) == 9):
            return jsonify(ok=False, mot="Un SIREN a 9 chiffres")
        if champ == "siren":
            valeur = valeur.replace(" ", "")
        cur = cx.execute(f"UPDATE clients SET {champ} = ? WHERE id = ?", (valeur or None, donnees.get("id")))
        if cur.rowcount != 1:
            return jsonify(ok=False, mot="Client introuvable : recharge la page")
        return jsonify(ok=True, mot="Enregistré")

    @app.post("/clients")
    def ajouter_client():
        nom = request.form.get("nom", "").strip()
        if nom:
            cx.execute("INSERT INTO clients(nom) VALUES (?)", (nom,))
            flash(f"Client « {nom} » ajouté : complète son adresse et son SIREN.")
        return redirect(url_for("clients"))

    return app


def app_par_defaut() -> Flask:
    """Point d'entrée de « flask --app facturation.app:app_par_defaut run »."""
    from facturation.premier_lancement import pre_remplir
    application = creer_app()
    pre_remplir(application.config["CX"])
    return application
