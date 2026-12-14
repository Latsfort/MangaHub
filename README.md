# MangaHub

Gestionnaire de mangas auto-hébergé pour Docker : recherche dans des sources autorisées, import local, éditions, chapitres, tomes, couvertures, CBZ et intégration Kavita/Komga.

Phase 2 en revue. MangaHub recherche les notices, organise les éditions et les tomes, crée des CBZ avec ComicInfo.xml et mémorise la lecture. Le fonctionnement local reste possible sans compte ni catalogue externe. Par défaut, seul l’ordinateur hôte accède au service. Consulter le [guide de phase 2](docs/PHASE2.md) avant toute activation du profil réseau.

## Windows

Installer uv et Node.js 24 avec npm puis double-cliquer sur **Lancer MangaHub.bat**. Le lanceur prépare les dépendances, construit l’interface et ouvre le navigateur après le contrôle de santé. Si npm est absent, il utilise le build dist existant. Arrêter avec Ctrl+C dans sa fenêtre. Les variables d’environnement PORT, CONFIG et LIBRARY sont prises en compte. Le fichier .env est destiné à Compose. Après un changement du verrou npm, exécuter `npm ci`.

Avant de passer depuis la première version, arrêter l’application et sauvegarder les volumes config et library ensemble. Réutiliser les mêmes chemins. La migration SQLite v2 s’exécute au démarrage.

## Installation Docker Compose

1. Copier `.env.example` dans `.env`. Les valeurs par défaut créent deux volumes Docker nommés. Pour déposer facilement des médias depuis l’hôte, définir `LIBRARY_DIR=./library` et éventuellement `CONFIG_DIR=./config`. Créer ces dossiers et donner à l’UID 10001 les droits nécessaires en lecture et écriture. Utiliser un dossier dédié et un système de fichiers compatible avec les liens physiques sous Linux.
2. Exécuter `docker compose config`, puis `docker compose up -d --build`. Vérifier `docker compose ps` et [la santé de l’API](http://127.0.0.1:8787/api/health).
3. Ouvrir [MangaHub](http://127.0.0.1:8787). Si le port est occupé, changer PORT dans .env. Arrêter avec `docker compose down` en conservant les volumes.

## Essai manuel

Déposer uniquement des médias autorisés dans le volume library selon cette arborescence. Pour un volume nommé, copier le dossier Série avec `docker compose cp ./Atlas mangahub:/library/inbox/`.

```text
inbox/
  Atlas/
    FR - Original/
      Chapitre 1/
        2.png
        10.png
      Chapitre 2.cbz
    EN - Original/
      Chapitre 1.cbz
```

1. Cliquer sur **Importer le dossier inbox**, puis chercher Atlas dans Découvrir. Ouvrir la série dans Bibliothèque. Chaque dossier d’édition sépare les traductions. Le préfixe de langue de deux ou trois lettres est facultatif.
2. Choisir FR, sélectionner les chapitres 1 à 2 puis **Créer les CBZ**. Vérifier les deux tâches dans Activité. Sur une tâche longue, tester Annuler puis Reprendre.
3. Ouvrir les fichiers indiqués dans `cbz/` avec un lecteur ZIP. Vérifier que 0001.png correspond à 2.png, que les originaux sont intacts et que l’édition EN reste disponible. Réimporter et redémarrer pour vérifier la persistance et l’absence de doublons.

## Développement hors Docker

Installer uv, Python 3.12 et Node 24 avec npm. Depuis la racine du dépôt, exécuter les commandes suivantes.

```sh
uv sync --frozen
npm ci
npm run build
uv run uvicorn main:app --host 127.0.0.1 --port 8787
```

Les dossiers par défaut sont `./config` et `./library`. Les variables CONFIG et LIBRARY les remplacent hors Compose. Utiliser un seul processus. Pour le développement React, lancer aussi `npm run dev` avec le serveur API sur 8787.

Consulter [les tests, captures et limites](docs/PROJECT_STATE.md) et [l’architecture](docs/ARCHITECTURE.md).

Pilotage : issues GitHub, développement Codex, revue avant fusion.
