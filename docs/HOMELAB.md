# Installer MangaHub sur Ubuntu Server

Ce guide prépare une installation Docker autonome. Aucun accès au serveur n’est nécessaire pour tester le projet. Choisir **soit Compose, soit Portainer** pour gérer la même instance. Ne jamais lancer deux piles avec le même fichier SQLite.

## 1. Préparer les répertoires

Installer [Docker Engine pour Ubuntu avec le module Compose](https://docs.docker.com/engine/install/ubuntu/). Vérifier que `docker compose version` répond. Sur le serveur, depuis un compte non root disposant des droits Docker, lancer `id -u` et `id -g`. Noter ces nombres pour PUID et PGID. Si le groupe des médias est différent, employer son identifiant numérique pour PGID.

| Dossier hôte | Contenu |
|---|---|
| /srv/homelab/appdata/mangahub | SQLite, couvertures, éventuel sorties.json |
| /srv/homelab/data/media/scan | inbox, cbz et exports |
| /srv/homelab/appdata/mangahub-tls | Autorité locale de Caddy et clés privées |

Pour une **nouvelle installation** uniquement, créer les dossiers absents. Utiliser les identifiants choisis à la place de 1000. Si un dossier existe déjà, examiner ses droits et son contenu. Ne pas changer récursivement le propriétaire d’un dossier partagé.

```sh
sudo install -d -m 0750 -o 1000 -g 1000 /srv/homelab/appdata/mangahub
sudo install -d -m 0750 -o 1000 -g 1000 /srv/homelab/data/media/scan
sudo install -d -m 0700 /srv/homelab/appdata/mangahub-tls
```

Le processus a besoin d’écrire dans les deux premiers dossiers. Privilégier un disque local pour SQLite et un système de fichiers acceptant les liens physiques dans scan. Les sources à importer vont dans `scan/inbox/Série/FR - Édition/Chapitre 1/` ou dans un fichier Chapitre 1.cbz au même niveau. Attendre la fin de chaque copie avant de rendre un dossier visible, par exemple en retirant son point initial après transfert.

## 2. Construire les images

Dans un dossier de travail distinct des données, récupérer le dépôt avec un compte ayant accès. Ne pas placer de jeton dans la commande. Pendant la revue, la branche est feat/phase-3.

```sh
git clone --branch feat/phase-3 https://github.com/Latsfort/MangaHub.git
cd MangaHub
docker build -t mangahub:phase3 .
docker build -f Dockerfile.gateway -t mangahub-gateway:phase3 .
docker run --rm -it caddy:2-alpine caddy hash-password
```

Entrer un mot de passe unique dans l’invite. Conserver le mot de passe dans le gestionnaire de mots de passe et récupérer seulement l’empreinte bcrypt produite. Les deux images sont locales au moteur Docker ciblé. Aucun registre privé ni fichier Caddy monté depuis le poste du navigateur n’est nécessaire.

## 3. Choisir le mode de déploiement

### Avec Compose

Copier `homelab.env.example` dans `homelab.env`, puis exécuter `chmod 600 homelab.env`. Renseigner PUID, PGID, LAN_IP avec l’IPv4 privée fixe du serveur et LAN_HASH avec l’empreinte entre apostrophes simples. Laisser VERSION à phase3. Garder les chemins par défaut et le port 8443 s’il est libre. Ne pas utiliser 0.0.0.0 ni une IP publique. Le fichier .env du mode de développement ne remplace pas homelab.env.

```sh
docker compose --env-file homelab.env -f compose.homelab.yaml config --quiet
docker compose --env-file homelab.env -f compose.homelab.yaml up -d --wait
docker compose --env-file homelab.env -f compose.homelab.yaml ps
```

### Avec Portainer

Sur l’environnement **Docker Standalone** qui contient les deux images, ouvrir **Stacks → Add stack → Web editor**. Donner le nom mangahub et copier le contenu de compose.homelab.yaml. Renseigner les variables du modèle dans Environment variables. Dans un champ de valeur Portainer, saisir le hash brut, sans les apostrophes du fichier. Garder la récupération forcée d’images désactivée. Cliquer sur **Deploy the stack**, puis vérifier que mangahub devient healthy et gateway running. [Guide officiel des stacks](https://docs.portainer.io/user/docker/stacks/add). L’éditeur Portainer lui-même n’a pas été utilisé dans les essais.

## 4. Accéder au service

Le seul port publié par cette pile est celui de Caddy en HTTPS. N’autoriser que le LAN de confiance au pare-feu, vérifier les règles de publication Docker et ne pas rediriger le port sur Internet. Transférer uniquement le certificat public `/srv/homelab/appdata/mangahub-tls/caddy/pki/authorities/local/root.crt` de manière sûre. Comparer son empreinte sur le serveur et le client avant de lui accorder confiance. Ne jamais partager la clé privée. Pour tester sans configurer le magasin de certificats du client, remplacer IP_DU_SERVEUR dans la commande suivante.

```sh
curl --cacert root.crt -u manga https://IP_DU_SERVEUR:8443/api/health
```

Saisir le mot de passe à l’invite. Le résultat attendu est un statut ok. Sans identifiants, le service doit répondre 401. Ouvrir la même adresse sans /api/health dans le navigateur qui fait confiance au certificat. Utiliser le compte partagé **manga**. En cas d’erreur TLS, vérifier l’IP et le certificat, sans désactiver la validation.

## 5. Kavita et Komga

Le profil active EXPORT_READERS=1. Les nouvelles archives sont créées avec les permissions 0640 et exposées par liens physiques. Accorder au lecteur le même groupe et un accès en lecture seule. Pour les anciennes archives, vérifier les droits existants. Utiliser l’une des racines suivantes ou deux bibliothèques séparées.

- `/srv/homelab/data/media/scan/exports/Chapitres`
- `/srv/homelab/data/media/scan/exports/Tomes`

Chaque racine regroupe la série et son édition dans un dossier, avec un suffixe c ou v quand le numéro est connu. Les CBZ générés contiennent ComicInfo.xml. Ne pas indexer tout scan pour éviter les doublons. Ne pas autoriser les lecteurs à modifier ces fichiers, car les liens partagent le même contenu que les sorties originales. Les exports sont ajoutés sans effacer les anciens. En cas de conflit, un suffixe identifiant distingue les sorties. Vérifier la détection dans le lecteur choisi, surtout pour les hors-série. Voir [conventions Kavita](https://wiki.kavitareader.com/guides/scanner/manga/) et [métadonnées Komga](https://komga.org/hr/docs/guides/scan-analysis-refresh/). Il n’y a ni appel à leurs API ni modification de leurs réglages.

## 6. Sauvegarder, mettre à jour et restaurer

Arrêter uniquement la pile MangaHub dans Portainer ou via `docker compose --env-file homelab.env -f compose.homelab.yaml stop`. Suspendre les copies dans inbox. Prévoir assez de place et conserver l’archive chiffrée hors du serveur. L’exemple couvre les chemins par défaut. Sauvegarder aussi homelab.env ou les variables Portainer séparément, ainsi que le numéro de version des images.

```sh
archive="$HOME/mangahub-$(date +%Y%m%d-%H%M%S).tar"
sudo tar -C /srv/homelab -cf "$archive" appdata/mangahub appdata/mangahub-tls data/media/scan
sudo chmod 600 "$archive"
sudo tar -tf "$archive" >/dev/null
sudo sha256sum "$archive"
```

Pour une mise à jour, construire les deux images avec la même nouvelle étiquette, par exemple phase3b, et conserver les précédentes. Modifier seulement VERSION puis redéployer avec les mêmes volumes. SQLite migre au démarrage. Contrôler santé, bibliothèque, lecture et suivis.

Pour restaurer, vérifier l’empreinte de sa propre sauvegarde et l’extraire **dans un nouveau répertoire vide**, sans écraser les données courantes.

```sh
restore=$(sudo mktemp -d /srv/homelab/restauration-XXXXXXXX)
sudo tar -C "$restore" -xf "$archive"
echo "$restore"
```

Régler CONFIG_DIR, LIBRARY_DIR et TLS_DIR sur les trois dossiers extraits sous ce nouveau chemin, reprendre la version sauvegardée et redémarrer. Vérifier les droits de traversée du dossier parent pour les éventuels lecteurs externes. Tester une page et une tâche. En cas de retour arrière, restaurer les données avec l’image correspondante. Ne pas exécuter une ancienne application sur une base déjà migrée.
