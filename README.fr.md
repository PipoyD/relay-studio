<p align="center"><img src="assets/relay-logo.png" alt="Relay Studio" width="96"></p>

# Relay Studio

[English](README.md) | Français

Relay Studio est un espace de travail Windows pour Claude Code. Il permet de reprendre les conversations locales, de coordonner plusieurs sessions et de suivre les dépenses de l’API Anthropic.

**Version actuelle :** 3.7.0 RC13, une version de test. Les téléchargements sont disponibles dans les [releases GitHub](https://github.com/PipoyD/relay-studio/releases).

## Fonctionnalités

- Sessions simultanées, communication entre conversations, files d’attente et reprise des messages.
- Modèles et effort de raisonnement configurables, contexte et compactage natifs.
- Consommation quotidienne, historique local, budgets glissants et limites de délégation.
- Clés API personnelles dans le coffre Windows, bascule contrôlée et statut en cas de crédits insuffisants.
- Questions de Claude, permissions, tâches, différences de fichiers, recherche et export Markdown.
- Modification d’un message avec création d’une branche de conversation, retour de fichiers avec aperçu et confirmation lorsque les modifications sont compatibles.
- Interface en français et anglais, paramètres de performance et notifications Windows.

## Installation

Consulte le [guide d’installation](docs/INSTALLATION.fr.md) pour les prérequis, le téléchargement, la configuration, les mises à jour et la compilation.

Relay utilise Claude Code, Git pour Windows et Python 3.11 ou supérieur. L’exécutable inclut les bibliothèques Python nécessaires à l’application. Une clé API Anthropic personnelle est requise.

## Confidentialité et facturation

Les conversations et les données de Relay restent localement. Les requêtes Claude sont envoyées à Anthropic et facturées selon tes crédits API. Les coûts affichés sont des estimations, pas des factures. Le mode Accès complet peut exécuter des commandes et modifier des fichiers : utilise-le uniquement dans tes projets de confiance.

Relay Studio est un projet indépendant, sans affiliation avec Anthropic. Aucun binaire Claude Code n’est redistribué.

## Licence

[MIT](LICENSE)
