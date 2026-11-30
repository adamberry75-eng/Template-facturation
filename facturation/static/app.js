// Pages de réglages : chaque champ s'enregistre quand on le quitte (ou sur Entrée) ;
// une liste s'enregistre au changement. Un mot bref sous le champ confirme.
document.querySelectorAll("[data-enregistre]").forEach((champ) => {
  const mot = champ.parentElement.querySelector(".mot");
  let derniere = champ.value;
  const enregistrer = async () => {
    if (champ.value === derniere) return;
    const corps = { champ: champ.name, valeur: champ.value };
    if (champ.dataset.id) corps.id = Number(champ.dataset.id);
    try {
      const r = await fetch(champ.dataset.enregistre, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corps),
      });
      const rep = await r.json();
      mot.textContent = rep.mot;
      mot.classList.toggle("non", !rep.ok);
      if (rep.ok) derniere = champ.value;
    } catch {
      mot.textContent = "Pas enregistré : l'app ne répond plus";
      mot.classList.add("non");
    }
  };
  const evenement = champ.tagName === "SELECT" ? "change" : "blur";
  champ.addEventListener(evenement, enregistrer);
  champ.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); enregistrer(); } });
});

// Nouvelle facture : ajouter et retirer des lignes.
const corpsLignes = document.querySelector("#lignes tbody");
const modele = document.querySelector("#modele-ligne");
document.querySelector("#ajouter-ligne")?.addEventListener("click", () => {
  corpsLignes.appendChild(modele.content.cloneNode(true));
  corpsLignes.lastElementChild.querySelector("input").focus();
});
corpsLignes?.addEventListener("click", (e) => {
  const bouton = e.target.closest(".retirer");
  if (bouton && corpsLignes.rows.length > 1) bouton.closest("tr").remove();
});

// Sorte de facture : le champ « prestation » et les acomptes ne valent que pour l'une ou l'autre.
const sorte = document.querySelector("#sorte");
const majSorte = () => {
  if (!sorte) return;
  document.querySelectorAll("[data-pour]").forEach((el) => { el.hidden = el.dataset.pour !== sorte.value; });
};
sorte?.addEventListener("change", majSorte);
majSorte();

// Acomptes : ne montrer que ceux du client choisi.
const choixClient = document.querySelector("#client_id");
const majAcomptes = () => {
  document.querySelectorAll("[data-client]").forEach((el) => {
    const visible = el.dataset.client === choixClient.value;
    el.hidden = !visible;
    if (!visible) el.querySelector("input").checked = false;
  });
  const aucun = document.querySelector("#aucun-acompte");
  if (aucun) aucun.hidden = !![...document.querySelectorAll("[data-client]")].find((el) => !el.hidden);
};
choixClient?.addEventListener("change", majAcomptes);
if (choixClient) majAcomptes();
