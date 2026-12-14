# État du projet
# Phase 1 en revue le 14 décembre 2026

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

Après installation et build, reproduire avec les commandes suivantes. Le test Chromium utilise un répertoire temporaire, un port local dynamique et réécrit les deux captures avec des données de test.

```sh
uv run ruff check *.py tests
uv run python -m pytest -q
npm test
npx playwright install chromium --only-shell
node tests/browser.mjs
```

![Sélection d’un intervalle](serie.png)

[Voir le suivi sur mobile](mobile.png)

## Limites

- Import manuel de 20 000 chapitres au maximum. La validation intervient à la création du CBZ. JPEG, PNG et WebP fixes, sans sous-dossiers pour les dossiers images. Les autres extensions sont ignorées.
- 2 000 entrées, 32 Mio par page, 20 millions de pixels par image et 512 Mio décompressés par chapitre. ZIP standard sans chiffrement, stocké ou Deflate, ratio maximal 200, répertoire central de 1 Mio au plus. Les métadonnées et fichiers annexes ne sont pas recopiés.
- Reprise depuis le début du chapitre. Les fichiers .part laissés par un arrêt brutal peuvent subsister. Les chemins identifient les chapitres. Renommer crée une nouvelle identité. Remplacer le contenu au même emplacement ne régénère pas une tâche terminée. Les sorties supprimées manuellement ne sont pas réconciliées.
- Un seul worker et une seule instance. Réserver les volumes à des utilisateurs de confiance et ne pas déplacer les fichiers pendant leur traitement. Le test Windows ne couvre pas la publication par lien physique sous Linux.
- Aucun domaine autorisé. Toute configuration distante non vide est refusée. Aucun client HTTP de téléchargement ni suivi de redirections. Nouvelle revue nécessaire avant d’activer un fournisseur distant.
