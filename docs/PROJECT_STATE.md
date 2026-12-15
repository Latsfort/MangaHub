# État du projet

## Sources de mangas avant la phase 4

Branche feat/sources issue de feat/phase-3 (55152da). [Guide et matrice des intégrations](IMPORTS.md). SQLite v5 conserve les dossiers surveillés et les observations. Sauvegarder configuration et bibliothèque ensemble avant migration. Pour revenir en arrière, restaurer les deux sauvegardes avec l’ancienne version.

Import multiple CBZ et EPUB illustrés compatibles, surveillance persistante de trois arborescences, diagnostic et récupération à la demande depuis Komga. Pas de synchronisation des suppressions ni de la progression externe. Aucun connecteur de collecte pour les sites de scans.

Validation locale avec 29 tests Python, 2 tests frontend, compilation TypeScript/Vite et Chromium ordinateur et mobile. Test Docker avec serveur Komga éphémère et authentification par compte. Les autres arborescences sont reproduites sur fichiers de test. Les éditions commerciales françaises restent à vérifier avec des exemplaires acquis légalement.

## Phase 3 en revue le 15 décembre 2026

Branche feat/phase-3 issue de feat/phase-2 au commit 93edd37. Les PR précédentes ne sont pas fusionnées. [Guide du suivi et des sources](SOURCES.md) · [Installation et restauration](HOMELAB.md).

| Vérification | Résultat observé |
|---|---|
| Windows | 23 tests pytest, 2 tests Vitest, Ruff, TypeScript et Vite réussis. Avertissements hérités de Starlette et lucide-react |
| Données | Migrations depuis v1 et v2, conservation d’une sortie et d’une progression, contrôles répétés, délais après redémarrage, isolation des éditions et limites de droits |
| Chromium | Import, génération par chapitre et tome, trois modes, reprise après rechargement, suivi, vérification, lecture depuis le suivi, arrêt et sonde locale. Ordinateur et largeur mobile 390 px |
| The Met en direct | 13 notices compatibles trouvées. Récupération automatique de l’objet 57679, CBZ compact de 5 pages vérifié. Essai distinct via manifeste local et vérification de déduplication |
| Flux éditeur | Tests isolés avec octets générés, empreinte erronée puis valide. Aucun catalogue tiers de ce format validé en production |
| Docker Ubuntu | [Pipeline sur runner isolé](https://github.com/Latsfort/MangaHub/actions/runs/49490955978) avec démarrage réel, TLS, authentification, UID et GID, import automatique, validation ZIP et mode 0640, sauvegarde de config et library, restauration dans de nouveaux chemins puis redémarrage |
| Consommation | Échantillon au repos après restauration de la petite collection de test, 42,32 Mio et 0,22 % CPU pour MangaHub, 12,48 Mio et 0 % pour Caddy. Pas un test de charge |

### Reproduire et vérifier

Depuis la racine, exécuter les commandes de test indiquées plus bas après installation et build. Le scénario navigateur actualise [la capture mobile](suivi.png). Le script tests/homelab.sh est réservé au runner GitHub Actions et impose des chemins temporaires. Pour le parcours utilisateur, importer deux éditions, en suivre une seule, ajouter un chapitre dans chaque dossier puis vérifier que seule l’édition suivie crée une tâche. Tester également une date future de manifeste, la persistance du suivi et l’arrêt sans suppression des originaux.

### Limites actuelles

Pas de connexion au homelab, ni de test physique du LAN, ni de manipulation de l’interface Portainer, Kavita ou Komga. Les exports CBZ sont vérifiés sur disque. Un seul planificateur, une progression partagée et aucune reprise au milieu d’un fichier. Les repères de numérotation restent indicatifs. Les requêtes d’inventaire du Met sont bornées et les reproductions sont partielles. Les autres œuvres exigent des fichiers locaux ou un flux autorisé. Aucune activation d’Anime-Sama ou de SushiScan.
## Phase 2 en revue le 14 décembre 2026

Branche feat/phase-2 issue de feat/phase-1 au commit 65d4676. PR #2 conservée. [Guide des nouveautés, captures et procédure manuelle](PHASE2.md).

| Vérification | Résultat observé |
|---|---|
| Windows | Ruff, build TypeScript/Vite, 13 tests pytest et 2 tests Vitest réussis |
| Migration | Base v1 avec tâche terminée, deux passages de la migration, chemin de sortie conservé |
| Chromium | Sélection de trois chapitres, génération, correction de tome, lecture simple, double et verticale, reprise à la page 2 après rechargement à 390 px |
| Réseau réel | Recherche Kitsu et récupération d’une couverture. Recherche Open Library et 27 éditions de Naruto 01. Jikan en délai dépassé. Redirection de couverture Open Library refusée |
| The Met | Recherche Hokusai manga et import CC0 de cinq images de l’objet 57679 dans un dossier temporaire, lecture visible dans Chromium |
| Lanceur Windows | Lancer MangaHub.bat --check sur base temporaire, port 48876, API et interface en HTTP 200 puis arrêt. Build existant, npm absent. Ouverture automatique du navigateur système non vérifiée |
| Linux et Docker | [Exécution GitHub Actions](https://github.com/Latsfort/MangaHub/actions/runs/49400949052) sur Ubuntu, tests, build, navigateur, Compose, démarrage non-root et contrôle de santé réussis |
| Passerelle LAN | [Validation GitHub Actions](https://github.com/Latsfort/MangaHub/actions/runs/49401968810) sur boucle locale avec certificat vérifié, HTTP 401 anonyme et succès authentifié après correction de la sélection du certificat sans SNI. Pas de test sur le réseau physique |

### Reproduction

Après installation selon le README, exécuter les commandes de test ci-dessous. Pour ajouter le test facultatif avec réseau et créer docs/lecture.png, définir LIVE_MET=1 avant de lancer le script. Les médias de test restent dans un dossier temporaire. Aucun déploiement sur le homelab.

### Limites actuelles

- Les notices ne sont pas fusionnées automatiquement entre catalogues. Les champs varient selon le fournisseur. Les titres traduits dépendent des éditions disponibles ou d’une saisie complémentaire. Les téléchargements de planches sont limités au Met et synchrones, sans reprise partielle.
- Les numéros explicites de tome et de chapitre font foi. Les alertes sur les numéros entiers repèrent les trous internes et doublons de numérotation par édition, sans déduire le début ou la fin d’une série. Pas de comparaison visuelle des pages.
- Limites de phase 1 conservées, avec une entrée réservée à ComicInfo.xml, donc 1 999 pages par CBZ généré. Les sorties absentes sont détectées au prochain scan. Le remplacement d’un original au même chemin ne modifie pas les archives terminées.
- Une seule instance, une progression partagée, aucun compte applicatif individuel. Ne jamais exposer directement le serveur sur Internet.

## Historique de la phase 1 au 14 décembre 2026

M01 à M04 livrés pour le parcours local. Voir [l’installation et le scénario manuel](../README.md). Aucune autorisation de téléchargement distant vérifiée. Le catalogue local constitue la solution de repli prévue dans #1. Le homelab reste inchangé.

## Validation Windows

| Vérification | Résultat |
|---|---|
| Ruff, TypeScript et Vite | Réussis. Vite ignore les directives use client de lucide-react |
| pytest | 10 réussites. Avertissement de dépréciation httpx du client de test Starlette |
| Vitest et Testing Library | 1 réussite, intervalle et isolation des éditions |
| Chromium et Uvicorn réels | Import, bibliothèque, sélection de trois chapitres, trois tâches à 100 %, contrôle du débordement à 390 px |
| Compose autonome 2.39.4 config | Configuration valide, boucle locale et volumes vérifiés |
| Image et lancement Docker | Non testés, moteur Docker indisponible |

Après installation et build, reproduire avec les commandes suivantes. Le test Chromium utilise un répertoire temporaire et un port local dynamique.

```sh
uv run ruff check *.py tests
uv run python -m pytest -q
npm test
npx playwright install chromium --only-shell
node tests/browser.mjs
```

![Sélection d’un intervalle](serie.png)

[Voir le suivi sur mobile](mobile.png)

## Limites constatées en phase 1 avant les évolutions M05 à M07

- Import manuel de 20 000 chapitres au maximum. La validation intervient à la création du CBZ. JPEG, PNG et WebP fixes, sans sous-dossiers pour les dossiers images. Les autres extensions sont ignorées.
- 2 000 entrées, 32 Mio par page, 20 millions de pixels par image et 512 Mio décompressés par chapitre. ZIP standard sans chiffrement, stocké ou Deflate, ratio maximal 200, répertoire central de 1 Mio au plus. Les métadonnées et fichiers annexes ne sont pas recopiés.
- Reprise depuis le début du chapitre. Les fichiers .part laissés par un arrêt brutal peuvent subsister. Les chemins identifient les chapitres. Renommer crée une nouvelle identité. Remplacer le contenu au même emplacement ne régénère pas une tâche terminée. Les sorties supprimées manuellement ne sont pas réconciliées.
- Un seul worker et une seule instance. Réserver les volumes à des utilisateurs de confiance et ne pas déplacer les fichiers pendant leur traitement. Le test Windows ne couvre pas la publication par lien physique sous Linux.
- Aucun domaine autorisé. Toute configuration distante non vide est refusée. Aucun client HTTP de téléchargement ni suivi de redirections. Nouvelle revue nécessaire avant d’activer un fournisseur distant.
