# Suivi des éditions et politique des sources

Pour ses propres mangas, commencer par le [guide des archives, dossiers surveillés et serveurs Komga](IMPORTS.md). Le suivi ci-dessous concerne les flux distants et les éditions déjà indexées.

## Essayer le suivi

Depuis **Bibliothèque**, ouvrir une série, choisir la traduction puis **Suivre les sorties**. Vérifier la langue, la source et la fréquence. Pour une édition préfixée FR, EN ou JA, la langue est liée à cette édition. Pour un dossier sans préfixe, saisir un code de deux ou trois lettres. Cette préférence alimente ComicInfo.xml lors de la génération. Elle ne traduit pas les pages.

Le suivi est sur demande par défaut. Activer la case pour inclure aussi les éléments existants à la première vérification. Dans **Suivi**, utiliser **Vérifier maintenant** ou attendre le passage du planificateur. Une première détection du Met peut prendre une minute. Les préférences sont modifiables par édition. Arrêter un suivi retire ses échéances et ses demandes en attente. Les fichiers, les tâches CBZ déjà créées et l’historique sont conservés.

- **Dossier inbox** recherche les nouveaux dossiers et les CBZ dans cette édition. Aucune connexion externe. Un fichier local peut être lu avant sa conversion. Ne pas importer pendant une copie.
- **Hokusai manga · The Met · CC0** fonctionne sans manifeste. Dans Suivi, déplier la collection et choisir Suivre cette édition. La recherche interroge les 25 premiers résultats de l’API du musée pour Hokusai manga. L’adaptateur conserve les notices de Katsushika Hokusai portant un numéro explicite de recueil, une image et un statut public. Les notices sont en cache 24 h. Le droit est revérifié en direct avant l’import. Les résultats sont des extraits et n’impliquent aucune exhaustivité. Les images originales sont conservées par défaut. En qualité compacte, les planches sont réduites à 1 400 × 2 000 au maximum et encodées en JPEG à 85 %. Cette option ne modifie aucun fichier déjà présent.
- **Explorer le flux** recherche les éditions dans un manifeste local ou une URL autorisée. Choisir la série et son édition avant d’activer l’automatisation. Les numéros entiers du flux désignent des chapitres. Les planches du connecteur direct Met restent identifiées par leur numéro d’objet.

Pour une source distante, un nouvel élément est acquis par passage automatique. Les demandes explicites en attente ont priorité. Choisir **Récupérer** pour demander un élément disponible, puis **Lire**. Acquis signifie que l’original est disponible. L’état de création du CBZ reste distinct dans **Activité**. Le calendrier affiche uniquement les dates déclarées, en UTC. Les alertes de la fiche repèrent les trous internes et doublons de numérotation. Le compteur À récupérer compare les résultats distants arrivés à échéance aux originaux indexés. Il ne prédit pas les sorties absentes du catalogue.

![Suivi sur mobile](suivi.png)

## Flux JSON

Avec l’option locale, placer le manifeste dans `/config/sorties.json` (hors Docker, `config/sorties.json`). Exemple de sélection personnelle d’une reproduction du Met, où 1 est le numéro attribué dans cette sélection. La date est facultative et ne doit être saisie que si elle est connue.

```json
{"chapters":[{"title":"Estampes choisies","edition":"JA - Sélection","number":1,"met":57679}]}
```

Le manifeste local accepte uniquement les objets publics du Met. Un éditeur qui **autorise explicitement la récupération automatique** peut fournir un manifeste HTTPS sous le même format, avec des objets du Met ou des CBZ sous CC0. L’administrateur vérifie les droits de l’éditeur avant d’approuver son adresse. Une déclaration de licence et une empreinte n’établissent pas à elles seules la propriété des droits.

Pour un CBZ, remplacer met par les trois champs suivants.

| Champ | Valeur |
|---|---|
| file | Nom simple avec extension .cbz, lettres ASCII, chiffres, tirets ou soulignés. Fichier dans le même répertoire HTTPS que le manifeste. |
| license | CC0-1.0 |
| sha256 | Empreinte SHA-256 exacte, 64 caractères hexadécimaux minuscules |

Le champ optionnel day suit le format AAAA-MM-JJ. Avant cette date, la récupération est suspendue. Limites de 1 000 entrées, 1 000 000 octets de JSON, 32 Mio par CBZ reçu et contrôle de chaque page avant publication. Pas de doublon titre, édition, numéro. La qualité originale est requise pour un CBZ éditeur. Aucun éditeur tiers compatible avec ce format n’est fourni par défaut.

## Changer une adresse et diagnostiquer

Définir AUTHORIZED_FEEDS dans l’environnement de déploiement, avec une liste d’URL HTTPS complètes séparées par des virgules, sans espaces, sans paramètres, jetons, identifiants, port personnalisé ou fragment. Chaque chemin doit finir en .json. Redéployer pour modifier la liste. Dans **Sources**, sélectionner l’adresse approuvée. Un changement de flux suspend les imports automatiques et efface les demandes manuelles en attente de ce flux. Réexaminer les correspondances avant réactivation. Pour Kitsu, seuls kitsu.io et kitsu.app sont proposés. Les autres hôtes sont fixes. Les domaines retirés de la liste de flux sont refusés à la prochaine requête.

Les sondes testent la réponse du catalogue, le format du flux ou la présence d’inbox. Un HTTP 200 ne constitue pas un droit de téléchargement. Les durées et derniers résultats HTTP sont conservés en mémoire pendant la session. Hors ligne, la collection locale reste utilisable. Ne pas changer de domaine pour contourner un refus. Le transport vérifie les adresses globales et le certificat TLS, fixe l’adresse de connexion après résolution, refuse les redirections et applique une pause par hôte après un refus ou une limitation.

## Étude des sources du 15 décembre 2026

| Service | Décision |
|---|---|
| [The Met, politique Open Access](https://www.metmuseum.org/policies/frequently-asked-questions-image-and-data-resources) et [API](https://metmuseum.github.io/) | Source réelle testée. Import des images dont la notice est explicitement publique. [Objet 57679](https://www.metmuseum.org/art/collection/search/57679) testé de bout en bout. |
| [SushiScan, conditions publiées sur sushiscan.fr](https://sushiscan.fr/terms-of-use/) | La rubrique Conduite de l’utilisateur exclut les accès automatisés et la collecte. La reproduction nécessite aussi un consentement écrit. Pas de connecteur ni de sonde. Il faudrait une autorisation spécifique de l’opérateur et les droits sur les œuvres et traductions. |
| [Anime-Sama, catalogue](https://anime-sama.to/catalogue/) | Le catalogue affiche des scans et un planning. Aucune autorisation de collecte, de téléchargement automatisé ou de redistribution des planches n’a été vérifiée. Aucune intégration active. Une API documentée avec droits explicites pourrait permettre un suivi limité aux données concédées. |
| [MANGA Plus, conditions](https://mangaplus.shueisha.co.jp/terms/eng/) | Les fonctionnalités prévues dans l’application ne suffisent pas à autoriser un export automatique en CBZ. Aucune intégration de pages. |
| Kitsu, Jikan et Open Library | Notices et couvertures selon disponibilité, sans acquisition de pages. Voir [phase 2](PHASE2.md). |

Aucun contournement de CAPTCHA, session, anti-bot ou protection de lecture. L’import local de médias obtenus avec autorisation demeure indépendant des sites. Les résultats des tests de flux éditeur utilisent des fichiers générés, sans requête vers ces sites.
