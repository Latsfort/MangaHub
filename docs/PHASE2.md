# Guide de lecture et d’import

## Vérifier le parcours

1. Reprendre [l’installation](../README.md). Tester sur une copie de la bibliothèque, en particulier lors du premier passage en base v2. Pour revenir en v1, arrêter le service et restaurer la sauvegarde avec la version précédente.
2. Placer par exemple deux dossiers d’images nommés `Tome 1 Ch 1` et `Tome 1 Ch 3` sous `library/inbox/Atlas/FR - Original`. Ajouter une deuxième édition dans `EN - Original`. Importer et ouvrir la fiche. La première page disponible sert de couverture par défaut.
3. Déplier **Associer une notice et une couverture**. Chercher le vrai titre de la série, vérifier le résultat avant association. Les titres alternatifs peuvent être complétés par une liste séparée par des virgules. La notice est commune à la série locale. La sélection des chapitres reste propre à chaque édition.
4. Vérifier le signalement du chapitre 2 absent. Corriger le numéro de tome puis quitter le champ pour enregistrer. Vider le champ pour lever l’association. Une correction manuelle survit au prochain scan. Le bouton de création du tome rassemble les chapitres associés disponibles. Vérifier leur liste avant export, car un intervalle incomplet reste exportable. Deux numéros identiques bloquent la création du même tome.
5. Pour les CBZ individuels, utiliser les cases ou l’intervalle. Dans Activité, attendre la fin de la tâche. Ouvrir le ZIP et vérifier ComicInfo.xml, les pages et leur ordre. Les anciens CBZ ne sont jamais réécrits. Changer les membres d’un tome crée une nouvelle archive. Changer uniquement une notice ne réédite pas les fichiers déjà créés.
6. Cliquer sur **Lire** ou **Lire le tome**. Essayer les trois modes, inverser le sens, tester les flèches du clavier, fermer puis recharger. **Reprendre la lecture** sur l’accueil ouvre le dernier fichier à la page enregistrée. La bibliothèque filtre les séries déjà ouvertes, non lues ou avec tomes et trie par titre, activité ou taille.

![Fiche et sélection](phase2.png)

[Lecteur mobile avec une planche de Hokusai](lecture.png) · [Notice originale du Met, objet 57679](https://www.metmuseum.org/art/collection/search/57679)

## Sources et droits

Le contenu local reste sur la machine. Une recherche externe envoie les termes saisis au fournisseur choisi. Aucune recherche distante automatique au scan. Le navigateur utilise uniquement les routes locales. Les réponses sont conservées en SQLite pendant 24 h avant revalidation et réutilisées sur panne si disponibles. Les notices associées et les couvertures validées persistent hors connexion. Aucun processus de purge automatique.

| Source | Données et limites |
|---|---|
| [Kitsu](https://kitsu.io/) | Titres multilingues, genres, statut, synopsis et affiche originale selon la notice. |
| [Open Library](https://openlibrary.org/developers/api) | Auteurs, sujets, langues, titres des traductions et jusqu’à 30 éditions avec éditeur et ISBN lorsqu’ils sont présents. Les couvertures nécessitant une redirection restent indisponibles. |
| [Jikan](https://jikan.moe/) | Notices MyAnimeList selon disponibilité. Le service peut refuser ou limiter la recherche. |
| [The Met Collection API](https://metmuseum.github.io/) | Sélection des objets illustrés marqués isPublicDomain. L’import revérifie le statut sans cache, puis accepte au plus 30 images du domaine images.metmuseum.org. |

Dans **Découvrir**, sélectionner The Met, rechercher `Hokusai manga`, puis **Importer les planches CC0**. L’import conserve l’ordre fourni par le musée. Ces images sont des reproductions de collection, parfois partielles. Les conditions sont détaillées dans la [politique Open Access du Met](https://www.metmuseum.org/policies/frequently-asked-questions-image-and-data-resources). Les autres catalogues ne fournissent aucune page de lecture. Les droits sur les notices et couvertures restent ceux des ayants droit.

**Sources** présente le dernier état des hôtes contactés. HTTPS uniquement, hôtes prédéfinis, vérification des adresses IP avant connexion, certificat vérifié et redirections refusées. Intervalle minimal de 1,2 seconde par hôte, suspension après HTTP 403 ou 429. En cas de migration officielle de Kitsu, KITSU_HOST accepte kitsu.io ou kitsu.app. Ne pas changer d’adresse pour éviter une restriction. Un autre changement de domaine requiert une revue du code.

## Réseau local facultatif

Ne pas exposer l’API native sur le LAN. Le port 8787 reste lié à 127.0.0.1. Le profil suivant utilise Caddy, un certificat local et un compte partagé. Ne pas publier sur Internet.

1. Générer une empreinte bcrypt avec `docker run --rm -it caddy:2-alpine caddy hash-password` en saisissant un mot de passe unique dans l’invite.
2. Dans .env ignoré par Git, ajouter LAN_IP avec l’IPv4 privée fixe de l’hôte et LAN_HASH avec l’empreinte entre apostrophes pour préserver les caractères dollar. Ne jamais y inscrire le mot de passe en clair.
3. Lancer `docker compose -f compose.yaml -f compose.lan.yaml up -d --build`. Ne permettre le port TCP 8443 que depuis les appareils autorisés au pare-feu.
4. Extraire uniquement le certificat public avec `docker compose -f compose.yaml -f compose.lan.yaml cp gateway:/data/caddy/pki/authorities/local/root.crt ./root.crt`. Vérifier son empreinte sur un canal fiable avant d’accorder la confiance aux clients. Protéger le volume certificates qui contient la clé privée.
5. Tester en HTTPS sur le port 8443 de LAN_IP avec le compte manga. Sans identifiants la réponse attendue est HTTP 401. Pour arrêter le profil, exécuter `docker compose -f compose.yaml -f compose.lan.yaml down`. Aucun changement du réseau ou du pare-feu n’est réalisé par le lanceur.
