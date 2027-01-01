// guides.js – Textes du guide de chaque page (bouton « ? » en haut à droite), sauf la connexion.
// Des phrases simples pour tout le monde, puis une ligne « Côté technique » pour les curieux.

export const GUIDES = {
  "tableau-de-bord": {
    titre: "Tableau de bord",
    but: "Voir en un coup d'œil ce qui se passe : combien d'opérations ont été vérifiées et combien paraissent suspectes.",
    lire: "Les cartes du haut donnent les chiffres clés. La courbe montre l'argent échangé heure par heure : un point rouge signale des opérations suspectes.",
    faire: "Cliquez sur une alerte de la liste « Alertes en temps réel » pour l'ouvrir. Administrateur : le bouton en haut démarre ou met en pause la simulation.",
    technique: "Chaque heure simulée, le modèle XGBoost note les transactions et les alertes arrivent en direct par WebSocket.",
  },
  alertes: {
    titre: "Alertes",
    but: "Retrouver toutes les opérations signalées, des plus graves aux moins graves.",
    lire: "Rouge = risque élevé, orange = risque modéré. La colonne Statut dit où en est le dossier.",
    faire: "Filtrez si besoin, puis cliquez sur une ligne pour ouvrir le dossier.",
    technique: "Une alerte est créée quand le score du modèle dépasse le seuil d'alerte ; « élevé » au-delà du second seuil.",
  },
  investigation: {
    titre: "Dossier d'une alerte",
    but: "Décider si l'opération signalée est une fraude, avec toutes les informations au même endroit.",
    lire: "La jauge montre le niveau de risque, les raisons expliquent pourquoi l'opération a été signalée, et l'encadré du client donne sa réponse s'il en a donné une.",
    faire: "Prenez le dossier en charge, puis confirmez la fraude ou classez-la avec un commentaire. Partagez-la si un collègue doit être prévenu.",
    technique: "Les raisons viennent des valeurs SHAP : la contribution de chaque variable au score du modèle.",
  },
  transactions: {
    titre: "Transactions",
    but: "Rechercher n'importe quelle opération déjà vérifiée par la plateforme.",
    lire: "Une ligne = une opération. Les lignes rosées sont celles jugées suspectes.",
    faire: "Utilisez les filtres (compte, type, montant, dates) puis cliquez sur une ligne pour le détail.",
    technique: "Seules les transactions déjà analysées par le moteur (simulation) apparaissent ici.",
  },
  graphe: {
    titre: "Graphe transactionnel",
    but: "Voir avec quels autres comptes un compte échange de l'argent.",
    lire: "Un rond = un compte, une flèche = un envoi d'argent. La couleur indique le risque. À droite, le résumé du compte en quelques chiffres.",
    faire: "Saisissez un numéro de compte, puis cliquez sur un rond pour passer à ce compte.",
    technique: "Le graphe G = (comptes, transactions) est construit à partir des opérations analysées ; il montre les partenaires directs du compte.",
  },
  temps: {
    titre: "Analyse temporelle",
    but: "Suivre l'évolution dans le temps, pour toute la banque ou pour un seul compte.",
    lire: "Une seule courbe. Pour tous les comptes : l'argent échangé. Pour un compte : son solde après chaque opération. Une chute brutale jusqu'à 0 veut dire que le compte a été vidé.",
    faire: "Choisissez « Tous les comptes » ou cliquez sur un compte actif, puis passez de « Par heure » à « Par jour ».",
    technique: "Les variables temporelles (heure, rafales, délai depuis la dernière réception) expliquent 60 % des décisions du modèle.",
  },
  assistant: {
    titre: "Assistant IA",
    but: "Poser une question en français sur les alertes, les comptes ou les opérations.",
    lire: "L'assistant répond avec les données de la plateforme et met ses sources en lien sous la réponse. Il ne décide jamais à votre place.",
    faire: "Écrivez votre question ou cliquez sur une suggestion, puis vérifiez les sources citées.",
    technique: "Agent LLM (Gemini) à appel d'outils : il interroge la plateforme avec vos droits, sans voir directement la base.",
  },
  partages: {
    titre: "Partages",
    but: "Suivre les alertes que des collègues vous ont transmises, et celles que vous avez envoyées.",
    lire: "« Envoyé » = pas encore lu, « Reçu » = lu, « Pris en charge » = un collègue s'en occupe.",
    faire: "Ouvrez l'alerte reçue puis indiquez « Reçu » ou « Pris en charge » pour prévenir l'expéditeur.",
    technique: "Les partages et accusés de réception sont envoyés instantanément par WebSocket au seul destinataire.",
  },
  admin: {
    titre: "Administration",
    but: "Gérer la plateforme : lancer la simulation, créer les comptes des utilisateurs, importer des fichiers.",
    lire: "Chaque onglet correspond à une tâche. Le journal garde la trace de toutes les actions importantes.",
    faire: "Pour une démonstration : onglet Simulation, « Avancer d'un coup » de 24 heures, puis « Démarrer » en vitesse lente.",
    technique: "La simulation rejoue les transactions PaySim de la période de test, une heure simulée à la fois.",
  },
  modele: {
    titre: "Modèle IA",
    but: "Comprendre comment l'intelligence artificielle a été construite, comparée et choisie.",
    lire: "Les onglets suivent l'ordre du travail : les données, les mesures choisies, les modèles comparés, le modèle final, ses explications et l'assistant.",
    faire: "Parcourez les onglets de gauche à droite. Le dernier permet de régler les seuils d'alerte.",
    technique: "XGBoost, 13 variables, découpage chronologique, PR-AUC 0,83 et rappel 99,5 % sur la période de test.",
  },
  client: {
    titre: "Espace client",
    but: "Vérifier les opérations de votre compte que la banque trouve inhabituelles.",
    lire: "Chaque carte est une opération : son montant, sa date et le compte qui a reçu l'argent.",
    faire: "Si c'est bien vous, cliquez « C'est bien moi ». Sinon, cliquez « Ce n'est pas moi » : un conseiller s'occupe de votre dossier.",
    technique: "Votre réponse est transmise en direct au conseiller ; c'est lui qui prend la décision finale.",
  },
};
