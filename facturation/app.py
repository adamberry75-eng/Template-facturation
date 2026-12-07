"""Les écrans de l'app de facturation."""
import json
import os
import sqlite3
import threading
import time
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Callable

from flask import Flask, abort, flash, g, jsonify, redirect, render_template, request, send_file, url_for

from facturation import regles, synchro
from facturation.base import ouvrir
from facturation.donnees import LIBELLES_ETAT, date_fr, facture_complete
from facturation.montants import afficher_montant, lire_montant
from facturation.pdf import PdfImpossible, rendre_html
from facturation.rangement import ranger
from facturation.vault import ecrire_page_vault

SUPPORT = Path.home() / "Library" / "Application Support" / "Oumami Facturation"

# Listes fermées : ce que chaque page de réglages a le droit d'écrire.
CHAMPS_ASSOCIATION = ("nom", "adresse", "code_postal", "ville", "siret", "siren", "naf", "rna", "contact",
                      "telephone", "iban", "bic", "delai_jours", "mention_tva", "dossier_rangement", "page_vault")
CHAMPS_CLIENT = ("nom", "adresse", "code_postal", "ville", "siren", "rna")

MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
        "novembre", "décembre")

REPRIS = ("L'autre Mac a changé les factures depuis tout à l'heure : l'app a repris sa version. "
          "Rien n'est validé — relis la facture, puis valide à nouveau.")
TROP_VIEILLE = ("La version du NAS vient d'une app plus récente : mets l'app à jour sur ce Mac (GitHub Desktop), "
                "puis rouvre-la.")
OCCUPE = "L'autre Mac est en train de valider une facture : réessaie dans une minute."


def quand_fr(iso: str | None) -> str:
    """« 7 décembre à 10 h 00 »."""
    if not iso:
        return ""
    d = datetime.fromisoformat(iso)
    return f"{d.day} {MOIS[d.month - 1]} à {d.hour} h {d.minute:02d}"


def chemin_ici(chemin: str) -> Path:
    """Un chemin réglé sur l'autre Mac (/Users/<autre compte>/…) se retrouve dans le dossier personnel de ce Mac."""
    p = Path(chemin)
    if not p.parent.is_dir() and len(p.parts) > 3 and p.parts[1] == "Users":
        ici = Path.home().joinpath(*p.parts[3:])
        if ici.parent.is_dir():
            return ici
    return p


FILTRES = (("", "Toutes"), ("a_payer", "À payer"), ("en_retard", "En retard"), ("payee", "Payées"),
           ("brouillon", "Brouillons"))


def creer_app(chemin_db: Path | None = None, aujourd_hui: Callable[[], date] = date.today,
              dossier_pieces: Path | None = None, maintenant: Callable[[], datetime] = datetime.now,
              machine: str | None = None, delai_synchro: float = 15) -> Flask:
    app = Flask(__name__, template_folder="gabarits")
    app.secret_key = os.environ.get("FACTURATION_SECRET", uuid.uuid4().hex)
    cx = ouvrir(chemin_db or SUPPORT / "facturation.db")
    pieces = Path(dossier_pieces or SUPPORT / "pieces")
    app.config["CX"] = cx
    # Une seule connexion SQLite pour toute l'app : une requête à la fois, sinon les lectures se mélangent.
    verrou = threading.Lock()
    nom_mac = machine or synchro.nom_du_mac()
    # Ce que l'app sait du NAS entre deux comparaisons (au plus une toutes les delai_synchro secondes).
    nas = {"etat": "a_jour", "compare_a": None}

    def dossier() -> Path | None:
        racine = asso()["dossier_rangement"]
        return Path(racine) if racine else None

    def noter(etat: str) -> str:
        nas["etat"] = "a_jour" if etat in ("envoye", "repris") else etat
        nas["compare_a"] = time.monotonic()
        return etat

    def comparer() -> str:
        """Compare avec le NAS, sous le verrou de validation : jamais d'envoi pendant que l'autre Mac numérote."""
        d = dossier()
        if d is None:
            return noter("a_jour")
        try:
            with synchro.verrou_validation(d, maintenant()):
                return noter(synchro.synchroniser(cx, d, maintenant()))
        except synchro.ValidationEnCours:
            return nas["etat"]
        except synchro.NasAbsent:
            return noter("sans_nas")

    @app.before_request
    def prendre_verrou():
        if request.method == "POST":
            origine = request.headers.get("Origin") or request.headers.get("Referer") or ""
            if origine and not origine.startswith(("http://localhost", "http://127.0.0.1")):
                abort(403)
        verrou.acquire()
        g.changements = cx.total_changes
        if request.method == "GET" and request.endpoint not in ("static", "facture_html", "pdf"):
            attendu = nas["compare_a"] is None or time.monotonic() - nas["compare_a"] >= delai_synchro
            if attendu or request.args.get("verifier"):
                comparer()
            if nas["etat"] == "conflit" and request.endpoint != "deux_mac":
                return redirect(url_for("deux_mac"))
        elif request.method == "POST" and request.endpoint not in ("valider", "avoir", "reprendre_le_nas"):
            # Avant un changement, reprendre ce que l'autre Mac a fait, pour ne pas ouvrir un conflit pour rien.
            if comparer() == "conflit":
                if request.is_json:
                    return jsonify(ok=False, mot="Les deux Mac ont changé : recharge la page")
                return redirect(url_for("deux_mac"))
            g.changements = cx.total_changes

    @app.after_request
    def envoyer_les_changements(reponse):
        # Après chaque changement (brouillon, paiement, client, réglage…), la base part sur le NAS.
        if request.method == "POST" and not g.get("deja_envoye") and cx.total_changes != g.get("changements"):
            synchro.marquer_change(cx, nom_mac, maintenant())
            comparer()
        return reponse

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
        # Chaque changement qui touche le suivi réécrit la page du vault (la base part sur le NAS après la requête).
        page = asso()["page_vault"]
        return bool(page) and ecrire_page_vault(cx, chemin_ici(page), aujourd_hui())

    def donner_un_numero(action: Callable[[], object], sans_nas: str, retour: Callable[[], str]):
        """Valider, annuler, corriger : sous le verrou du NAS, après avoir vérifié que le NAS n'a pas avancé."""
        d = dossier()
        g.deja_envoye = True
        if d is None:
            flash(sans_nas)
            return redirect(retour())
        try:
            with synchro.verrou_validation(d, maintenant()):
                etat = noter(synchro.synchroniser(cx, d, maintenant()))
                if etat == "conflit":
                    return redirect(url_for("deux_mac"))
                if etat != "a_jour" and etat != "envoye":
                    flash({"repris": REPRIS, "sans_nas": sans_nas, "app_trop_vieille": TROP_VIEILLE}[etat])
                    return redirect(retour())
                avant = cx.total_changes
                reponse = action()
                if cx.total_changes != avant:
                    synchro.marquer_change(cx, nom_mac, maintenant())
                    noter("a_jour" if synchro.envoyer(cx, d, maintenant()) else "sans_nas")
                return reponse
        except synchro.ValidationEnCours:
            flash(OCCUPE)
        except synchro.NasAbsent:
            flash(sans_nas)
        return redirect(retour())

    def ranger_puis_vault(facture_id: int) -> None:
        racine = asso()["dossier_rangement"]
        if not racine:
            raise OSError("Aucun dossier de rangement réglé")
        ranger(cx, facture_id, Path(racine))

    @app.context_processor
    def partout():
        vu_le = cx.execute("SELECT verifie_le FROM synchro WHERE id = 1").fetchone()[0]
        return {"asso": asso(), "LIBELLES_ETAT": LIBELLES_ETAT, "nas_etat": nas["etat"], "nas_vu_le": quand_fr(vu_le)}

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

    def apercu_ou_liste(facture_id: int) -> str:
        if cx.execute("SELECT 1 FROM factures WHERE id = ?", (facture_id,)).fetchone():
            return url_for("apercu", facture_id=facture_id)
        return url_for("liste")

    @app.post("/factures/<int:facture_id>/valider")
    def valider(facture_id):
        return donner_un_numero(lambda: _valider(facture_id),
                                "Le NAS ne répond pas : la facture n'est pas validée. Vérifie Tailscale, puis réessaie.",
                                lambda: apercu_ou_liste(facture_id))

    def _valider(facture_id):
        try:
            numero = regles.valider(cx, facture_id, aujourd_hui(), ranger_puis_vault)
        except regles.FactureIncomplete as e:
            flash("Il manque : " + ", ".join(e.manques) + ".")
            return redirect(url_for("apercu", facture_id=facture_id))
        except PdfImpossible:
            flash("Le PDF n'a pas pu être fabriqué : la facture n'est pas validée. Réessaie ; "
                  "si ça recommence, vérifie que Google Chrome s'ouvre normalement.")
            return redirect(url_for("apercu", facture_id=facture_id))
        except FileExistsError:
            flash("Un PDF porte déjà ce numéro sur le NAS : la facture n'est pas validée. "
                  "Rien n'a été écrasé ; ouvre l'app sur l'autre Mac, puis réessaie ici.")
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
        return donner_un_numero(lambda: _avoir(facture_id, d),
                                "Le NAS ne répond pas : l'avoir n'est pas créé. Vérifie Tailscale, puis réessaie.",
                                lambda: url_for("avoir", facture_id=facture_id))

    def _avoir(facture_id, d):
        try:
            if request.form.get("corriger"):
                numero, neuf = regles.corriger(cx, facture_id, aujourd_hui(), ranger_puis_vault)
            else:
                numero, neuf = regles.annuler_par_avoir(cx, facture_id, aujourd_hui(), ranger_puis_vault), None
        except PdfImpossible:
            flash("Le PDF de l'avoir n'a pas pu être fabriqué : l'avoir n'est pas créé. Réessaie.")
            return redirect(url_for("avoir", facture_id=facture_id))
        except FileExistsError:
            flash("Un PDF porte déjà ce numéro sur le NAS : l'avoir n'est pas créé. "
                  "Rien n'a été écrasé ; ouvre l'app sur l'autre Mac, puis réessaie ici.")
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

    # ---- Les deux Mac ont changé chacun de leur côté ------------------------------------------

    @app.get("/deux-mac")
    def deux_mac():
        if nas["etat"] != "conflit":
            return redirect(url_for("liste"))
        try:
            c = synchro.differences(cx, dossier())
        except (OSError, sqlite3.Error):
            noter("sans_nas")
            return redirect(url_for("liste"))
        return render_template("deux_mac.html", c=c, quand_fr=quand_fr)

    @app.post("/deux-mac/reprendre")
    def reprendre_le_nas():
        g.deja_envoye = True
        if nas["etat"] == "conflit":
            try:
                with synchro.verrou_validation(dossier(), maintenant()):
                    synchro.ecarter_et_reprendre(cx, dossier(), maintenant())
                noter("a_jour")
            except synchro.ValidationEnCours:
                flash(OCCUPE)
                return redirect(url_for("deux_mac"))
            except (synchro.NasAbsent, OSError):
                flash("Le NAS ne répond pas : rien n'a changé. Vérifie Tailscale, puis réessaie.")
                return redirect(url_for("deux_mac"))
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
