# Ajouter ses mangas

## Lire un fichier maintenant

Dans **Bibliothèque**, choisir les fichiers d’une seule série et renseigner son titre et son édition, par exemple `FR - Éditeur - Intégrale`. Ouvrir la fiche puis la lecture. Séparer les langues et les traductions. Conserver les originaux. Une archive de tome reste un livre entier sans déduction de ses limites de chapitres.

MangaHub copie les CBZ validés dans `library/inbox/Série/Édition`. Pour un EPUB illustré compatible, il crée un CBZ dans l’ordre de lecture du livre. Une page doit correspondre à une seule image JPEG, PNG ou WebP, directement ou via une enveloppe XHTML ou SVG simple. Le texte recomposable, les compositions complexes, les livres chiffrés ou signalant des protections, PDF et CBR ne sont pas pris en charge. Aucune ressource externe n’est chargée. La conversion ne conserve pas la mise en page CSS ni les métadonnées complètes de l’EPUB.

## Ajouter une source sans programmer

Un outil externe autorisé peut déposer les livres dans un dossier dédié. Finir chaque copie sous un nom temporaire puis la renommer en .cbz ou .epub. Ne jamais utiliser les sorties de MangaHub comme entrée. Pour un flux distant compatible, suivre la [procédure des manifestes HTTPS](SOURCES.md). Un site arbitraire nécessite un adaptateur et des droits adaptés.

1. En lancement local, placer par exemple `library/drop/Mihon/Source/Série/01.cbz`. Avec Docker et un répertoire externe existant, définir `IMPORT_DIR=/chemin/absolu/vers/downloads` dans .env puis lancer `docker compose -f compose.yaml -f compose.imports.yaml up -d --build`. Le second fichier monte cette racine en lecture seule. Pour le homelab, remplacer compose.yaml par compose.homelab.yaml et conserver les options habituelles du déploiement. Accorder au processus la lecture des fichiers et la traversée des dossiers.
2. Ouvrir **Sources**. Choisir Mihon dans l’exemple local, ou la racine pour le montage downloads. Choisir la structure correspondant au contenu sous ce niveau.

| Contenu relatif | Usage |
| --- | --- |
| 01.cbz | Une série dont on saisit le titre |
| Série/01.cbz | Collection de séries |
| Source/Série/01.cbz | Plusieurs provenances séparées dans les éditions |

3. Renseigner l’édition puis **Surveiller**. Le contrôle automatique attend deux observations identiques de la taille et de la date de modification à environ une minute d’intervalle. Le contrôle manuel accélère le premier import une fois la copie terminée. Les dossiers et observations survivent au redémarrage. Arrêter la surveillance laisse les livres en place.

### Choisir le mode de raccordement

- [Mihon](https://mihon.app/docs/faq/downloads) utilise notamment downloads/Source/Série/Chapitre (identifiant).cbz. Copier ou synchroniser ce dossier par ses propres moyens. Pour la [source locale](https://mihon.app/docs/guides/local-source/), choisir le niveau Série/Archive. Les sauvegardes de l’application et les répertoires d’images brutes ne sont pas des archives.
- [Suwayomi Server](https://github.com/Suwayomi/Suwayomi-Server/blob/master/docs/Configuring-Suwayomi%E2%80%90Server.md) permet de configurer server.downloadAsCbz et server.downloadsPath. Vérifier l’arborescence effective avant de sélectionner un modèle. MangaHub n’exécute aucune extension Android.
- [Kavita](https://wiki.kavitareader.com/guides/scanner/manga/) et Komga peuvent partager les fichiers de leur bibliothèque si la profondeur correspond. Les sous-dossiers de tomes supplémentaires ne sont pas parcourus automatiquement. Les catalogues [OPDS Kavita](https://wiki.kavitareader.com/guides/features/opds/) et [OPDS Komga](https://komga.org/docs/guides/opds/) restent une piste. Aucun client OPDS ni échange de progression dans cette version.

## Parcourir Komga sans partager de disque

Définir `KOMGA_URL=https://livres.example.org` côté serveur, sans sous-chemin ni identifiants. Placer une clé API seule sur une ligne dans `komga.secret` dans le dossier de configuration de MangaHub, monté sous /config. Restreindre sa lecture au compte du service et protéger les sauvegardes. Autre possibilité, définir KOMGA_USER et mettre le mot de passe de ce compte dans ce fichier à la place de la clé. Utiliser un compte limité aux bibliothèques nécessaires avec droit de téléchargement. Recréer le conteneur après modification des variables.

Dans **Sources → Tester et parcourir Komga**, choisir un livre puis vérifier le titre et l’édition avant import. Le filtre porte sur la page courante de 40 livres. Le client utilise le [catalogue](https://komga.org/docs/openapi/get-books/) et le [fichier original](https://komga.org/docs/openapi/download-book-file/). Chaque import est volontaire. Seule la boucle locale 127.0.0.1 accepte HTTP, ce qui désigne le conteneur lui-même sous Docker. Les redirections sont refusées.

## Comprendre un échec

| Indication | Vérification |
| --- | --- |
| Dossier absent ou vide | Vérifier le montage, la profondeur, les extensions et les permissions. Liens et dossiers cachés sont ignorés. Éviter les surveillances imbriquées. |
| En attente | Laisser finir la copie. Si le fichier est corrigé, relancer le contrôle manuel pour réessayer les erreurs. |
| Conflit | À destination identique, le SHA-256 distingue doublon et contenu différent. Renommer la nouvelle archive ou séparer les éditions. Aucun écrasement. |
| Archive invalide | Vérifier l’intégrité, les noms de 100 caractères maximum, les plafonds de 2 000 entrées, 512 Mio décompressés, 32 Mio et 20 mégapixels par image. |
| Livre déjà observé | Une réussite inchangée est ignorée. Si la copie locale a disparu, arrêter puis recréer la surveillance pour reconstruire son index. |
| Komga inaccessible | Vérifier le nom réseau depuis le conteneur, le certificat et le port. Une redirection indique souvent une adresse de connexion ou un proxy. |
| HTTP 401, 403, 404 ou 429 | Vérifier respectivement le secret, les permissions, le livre ou la version de l’API, ou attendre avant de réessayer. |

## Trouver des livres

Les liens suivants servent à obtenir les livres auprès des distributeurs. Vérifier le droit d’usage personnel et de conversion de chaque édition. Aucun achat ni téléchargement automatique en boutique.

- En français, Numilog indique un téléchargement EPUB sans DRM pour [Inkya Gal Revolution ! T01](https://www.numilog.com/1886291/inkya-gal-revolution-t01.ebook) et [Crayon Shinchan T05](https://www.numilog.com/1839519/crayon-shinchan-t05.ebook). Vérifier le format au moment de la commande. La structure interne de ces éditions reste inconnue. Leur compatibilité n’est pas garantie.
- En anglais, l’auteur de [ARENOPIA #1](https://arenopia.itch.io/noan-01) propose notamment un CBZ gratuit. Choisir ce fichier manuellement. L’archive du titre n’a pas été testée.
- En japonais, [Densho810](https://densho810.com/free/) propose les volumes de Give My Regards to Black Jack de Shūhō Satō en PDF avec conditions de réutilisation. Ce format reste exclu de l’import.

## Sites de lecture en ligne

| Domaine examiné | Conditions et droits | Technique observée | Compatibilité |
| --- | --- | --- | --- |
| [SushiScan](https://sushiscan.fr/terms-of-use/) | Les conditions de sushiscan.fr excluent la collecte automatisée et exigent un accord écrit pour reproduire les contenus. Ne pas étendre cette conclusion à des domaines distincts. | Aucune sonde de récupération. Présence de CAPTCHA ou d’autres protections non déterminée. | Aucun accès automatisé, y compris au catalogue. Un accord de l’opérateur et les droits des titulaires seraient nécessaires. |
| [Anime-Sama](https://anime-sama.to/catalogue/) | Aucune permission vérifiée pour automatiser la collecte des scans. Aucune interdiction contractuelle précise établie ici. | Catalogue web et [page de connexion](https://anime-sama.to/login/). Cela ne démontre ni obligation de connexion pour chaque page ni présence d’un dispositif anti-bot. | Aucun flux de livres compatible et autorisé identifié. Un flux officiel de planning pourrait être évalué indépendamment des droits sur les images. |

Le moteur sait lire des archives, des manifestes conformes et l’API Komga. Il ne rend pas les lecteurs JavaScript et ne reprend pas les cookies du navigateur. Ni le caractère public d’une page ni l’existence d’une extension tierce ne suffisent à autoriser la récupération.

## Reproduire les essais

Exécuter les tests du README puis `node tests/browser.mjs` avec Chromium installé. Vérifier le dossier de type Mihon et la lecture après envoi mobile. Dans GitHub Actions uniquement, le workflow lance `bash tests/homelab.sh` pour le montage et `bash tests/komga.sh` pour un serveur temporaire avec compte et CBZ de test. L’authentification par clé et les serveurs réels Mihon, Suwayomi et Kavita n’ont pas fait l’objet de cet essai de bout en bout. Les tests de format utilisent des fichiers générés.
