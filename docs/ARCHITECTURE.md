# Architecture provisoire

## Implémentation M01 à M04

FastAPI sert le build Vite et les routes JSON de même origine. GET /api/catalog alimente la recherche dans le navigateur et le suivi par interrogation périodique. GET /api/search?q= renvoie les séries locales et éditions. POST /api/scan avec {} réindexe inbox dans une transaction. POST /api/jobs et /api/cancel acceptent un objet JSON avec un tableau ids.

La migration SQLite version 1 (PRAGMA user_version dans db.py) crée chapters et jobs dans config/hub.db. Sauvegarder les deux volumes à l’arrêt avant mise à niveau. La colonne output indexe les sorties. Le worker réclame une tâche dans une transaction courte, vérifie l’annulation entre les pages et lors de la publication, puis enregistre le résultat. Au démarrage, running revient en file et cancelling passe à cancelled.

Le contrat Provider et son implémentation Local résident dans providers.py. archive.py lit les entrées ZIP en mémoire une par une sans extraction sur disque. Le CBZ temporaire est synchronisé et relu pour vérifier ses CRC avant publication.

## Phase 2

La migration v2 ajoute volume, manual et members à chapters, puis metadata, cache et reading. Les lignes v1 et leurs identifiants sont conservés. Une génération de tome fige la liste ordonnée des chemins d’une seule édition. Son empreinte identifie la tâche dans la file existante. Les sorties restent immuables. Un nouveau scan signale une sortie disparue et permet sa régénération.

books.py expose assign, volume, read et position. Lecture et création utilisent les mêmes limites de validation. Les fichiers restent hors du répertoire public. Une page est décodée et validée avant réponse. Le lecteur sérialise ses écritures de progression.

remote.py concentre le transport HTTPS, le cache et les adaptateurs de notices. Les résultats externes sont associés à une série sur action explicite. Seul collect accepte une demande d’import, par numéro d’objet du Met. Voir [le guide](PHASE2.md).

## Phase 3

Le serveur démarre deux threads dans un seul processus. Le worker CBZ conserve sa file. Le planificateur automation.py consulte SQLite toutes les cinq secondes au repos. Il sérialise les contrôles sur le même verrou que les changements de configuration. Un fournisseur lent peut donc retarder un autre suivi. Les validations de réseau ne gardent aucune transaction d’écriture ouverte pendant les transferts.

La migration v3 ajoute follows (une ligne par couple série et édition), releases (dernier inventaire), pending (demandes manuelles), endpoints et history. Les changements de statut et les vérifications alimentent les 2 000 derniers événements, dont 100 présentés dans Activité. La v4 ajoute retry_at, attempts et deux index. Les échéances utilisent le temps Unix, les dates de sortie sont comparées en UTC. Les erreurs de suivi déclenchent des délais de 60, 300 puis 900 secondes avant retour à l’intervalle choisi. Les E/S temporaires de génération sont retentées trois fois, les erreurs de validation restent visibles sans boucle de reprise. Les tâches annulées ne repartent pas automatiquement.

Pour ajouter un connecteur de suivi, implémenter Connector dans connectors.py. list fournit des triplets référence stable, nom de fichier et date facultative. acquire revérifie les droits, valide et publie sans remplacement puis renvoie l’identifiant du chapitre local. Déclarer les qualités, enregistrer dans CONNECTORS et exposer uniquement les options compatibles dans Tracking.tsx. Tester droits refusés, redirections, reprise, collisions et séparation des éditions. Les adaptateurs de métadonnées restent dans remote.py. Aucun plugin externe n’est chargé dynamiquement.

exports.py expose une arborescence supplémentaire pour les lecteurs par liens physiques si EXPORT_READERS=1. Le service n’a besoin ni d’un jeton d’administration externe ni du socket Docker.

## Cible à terme
FastAPI/Python, React/TypeScript/Vite, SQLite avec migrations, Docker Compose. Worker persistant léger, adaptateurs de sources indépendants avec capacités catalogue et téléchargement autorisé distinctes. Entités Series, Edition, Chapter, Volume, Source, Job, LibraryFile, ReadingProgress. Provenance des métadonnées, validation des images, CBZ et ComicInfo.xml, écritures atomiques. Stockage configurable, volumes /config et /library, compatibles Kavita/Komga. Interface sombre française. Pas de Redis obligatoire. Sources inaccessibles : diagnostic et suspension, pas de contournement. Authentification et exposition réseau à traiter avant accès distant.
