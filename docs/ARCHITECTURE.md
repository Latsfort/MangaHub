# Architecture provisoire

## Implémentation M01 à M04

FastAPI sert le build Vite et les routes JSON de même origine. GET /api/catalog alimente la recherche dans le navigateur et le suivi par interrogation périodique. GET /api/search?q= renvoie les séries locales et éditions. POST /api/scan avec {} réindexe inbox dans une transaction. POST /api/jobs et /api/cancel acceptent un objet JSON avec un tableau ids.

La migration SQLite version 1 (PRAGMA user_version dans db.py) crée chapters et jobs dans config/hub.db. Sauvegarder les deux volumes à l’arrêt avant mise à niveau. La colonne output indexe les sorties. Le worker réclame une tâche dans une transaction courte, vérifie l’annulation entre les pages et lors de la publication, puis enregistre le résultat. Au démarrage, running revient en file et cancelling passe à cancelled.

Le contrat Provider et son implémentation Local résident dans providers.py. archive.py lit les entrées ZIP en mémoire une par une sans extraction sur disque. Le CBZ temporaire est synchronisé et relu pour vérifier ses CRC avant publication.

## Phase 2

La migration v2 ajoute volume, manual et members à chapters, puis metadata, cache et reading. Les lignes v1 et leurs identifiants sont conservés. Une génération de tome fige la liste ordonnée des chemins d’une seule édition. Son empreinte identifie la tâche dans la file existante. Les sorties restent immuables. Un nouveau scan signale une sortie disparue et permet sa régénération.

books.py expose assign, volume, read et position. Lecture et création utilisent les mêmes limites de validation. Les fichiers restent hors du répertoire public. Une page est décodée et validée avant réponse. Le lecteur sérialise ses écritures de progression.

remote.py concentre le transport HTTPS, le cache et les adaptateurs de notices. Les résultats externes sont associés à une série sur action explicite. Seul collect accepte une demande d’import, par numéro d’objet du Met. Voir [le guide](PHASE2.md).

## Cible à terme
FastAPI/Python, React/TypeScript/Vite, SQLite avec migrations, Docker Compose. Worker persistant léger, adaptateurs de sources indépendants avec capacités catalogue et téléchargement autorisé distinctes. Entités Series, Edition, Chapter, Volume, Source, Job, LibraryFile, ReadingProgress. Provenance des métadonnées, validation des images, CBZ et ComicInfo.xml, écritures atomiques. Stockage configurable, volumes /config et /library, compatibles Kavita/Komga. Interface sombre française. Pas de Redis obligatoire. Sources inaccessibles : diagnostic et suspension, pas de contournement. Authentification et exposition réseau à traiter avant accès distant.
