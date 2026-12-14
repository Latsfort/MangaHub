# Décisions provisoires

## Phase 2

- La politique réseau de phase 1 évolue uniquement pour les catalogues nommés dans [le guide](PHASE2.md). Une notice ne vaut jamais permission de télécharger des pages.
- Les noms explicites de tomes dans les chemins locaux font foi jusqu’à correction manuelle. Aucune répartition proportionnelle d’après le nombre total de tomes.
- La progression est commune à la bibliothèque. Le mode de lecture et la direction restent propres au navigateur.
- Le profil LAN est facultatif. Seul Caddy publie un port sur le réseau, avec HTTPS et authentification. Le service applicatif reste sur la boucle locale de l’hôte.
- Monorepo FastAPI/React/SQLite.
- Éditions distinctes, pas de mélange silencieux.
- Tomes basés sur correspondances fiables ou association manuelle.
- Providers autorisés et indépendants, pas de contournement des protections.
- Volumes configurables, pas de modification des autres services.

## Phase 1

- Une édition correspond au nom complet du dossier. Un préfixe tel que FR - ou EN · fournit la langue. Sans indication, le code est und.
- Aucune source distante approuvée. Le budget réseau des fournisseurs est nul. Tout futur adaptateur devra justifier ses droits et contrôler les destinations, la résolution DNS et chaque redirection avant activation.
- SHA-256 du chemin relatif comme clé de déduplication et nom de sortie. Publication sans remplacement, par lien physique sous Linux ou renommage sous Windows. Une sortie déjà présente est acceptée uniquement si son empreinte correspond.
