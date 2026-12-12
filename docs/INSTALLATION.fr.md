# Installer Relay Studio

[English](INSTALLATION.md) | Français

Guide pour Relay Studio 3.7.1 sur Windows 64 bits.

## Prérequis

- Windows 10 ou 11 (Windows 11 est la plateforme testée).
- [Claude Code](https://code.claude.com/docs/en/setup), installé séparément.
- [Git pour Windows](https://git-scm.com/download/win), notamment Git Bash.
- [Python 3.11 ou supérieur](https://www.python.org/downloads/windows/), accessible dans le PATH uniquement pour compiler ou lancer les sources. Le binaire 3.7.1 inclut son assistant autonome.
- Microsoft Edge, recommandé pour la fenêtre de bureau.
- Une [clé API Anthropic](https://platform.claude.com/) personnelle, avec un identifiant d’espace de travail si nécessaire.

Au lancement, 3.7.1 vérifie Claude Code et Git Bash et propose d’installer les composants manquants via WinGet, avec ton accord. Si WinGet est indisponible, utilise les liens officiels affichés. Pour un diagnostic manuel dans PowerShell :

```powershell
claude --version
git --version
```

## Installer l’exécutable

1. Télécharge `Relay-Studio-*.exe` depuis les [releases GitHub](https://github.com/PipoyD/relay-studio/releases), en choisissant la préversion si tu souhaites tester une RC.
2. Compare son empreinte SHA-256 avec celle affichée sur GitHub :

   ```powershell
   Get-FileHash -Algorithm SHA256 .\Relay-Studio-3.7.1.exe
   ```

3. Lance le fichier portable. Il n’est actuellement pas signé : ne l’exécute que si tu fais confiance à sa provenance et as vérifié son empreinte. Les bibliothèques Python sont incluses ; il n'est pas nécessaire d'installer `requirements.txt` pour utiliser le binaire.
4. Vérifie le diagnostic système et installe les composants manquants si nécessaire. Dans Paramètres, saisis la clé API et l’identifiant d’espace de travail si requis. Teste la connexion et active éventuellement la mémorisation dans le coffre Windows.
5. Choisis le dossier de travail, le modèle, l’effort, les limites de budget et les permissions.

## Mises à jour

Choisis le canal Stable ou Test dans les paramètres. Les RC utilisent Test par défaut. Relay vérifie l’empreinte du téléchargement et conserve l’ancien exécutable. Attends la fin des sessions avant l’installation.

Pour changer de version manuellement, quitte Relay, y compris depuis la zone de notification, puis lance le nouvel exécutable. Si une ancienne RC laisse une fenêtre Edge ouverte, ferme-la manuellement une fois. Les nouvelles versions ferment leur fenêtre dédiée lors de l’arrêt et de la mise à jour. Une erreur de connexion locale ne signifie pas que des sessions sont actives. Ne supprime pas `%LOCALAPPDATA%\RelayStudio` si tu souhaites conserver les paramètres, les dépenses et les messages récupérables. Les conversations Claude restent dans le dossier de configuration de Claude Code.

## Installation depuis les sources

```powershell
git clone https://github.com/PipoyD/relay-studio.git
cd relay-studio
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
.\scripts\run.ps1
```

Si l’activation du venv est bloquée, utilise directement son interpréteur Python pour installer les dépendances, sans modifier la politique d’exécution système. Configure ton terminal de manière habituelle avant de lancer les scripts.

Pour compiler :

```powershell
python -m pip install -r requirements-build.txt
.\scripts\build.ps1
```

Le binaire est généré dans `dist/`. Les dépendances d’exécution sont dans `requirements.txt`, et la dépendance de compilation PyInstaller dans `requirements-build.txt`.

## Vérification et dépannage

- Claude Code ou Git introuvable : relance le diagnostic dans les paramètres et vérifie les commandes dans un nouveau terminal. Python n’est nécessaire que pour les sources.
- Erreur API 400 espace de travail : retrouve l’identifiant dans Anthropic Console, ou utilise une clé limitée au bon espace.
- Crédits épuisés : vérifie la console Anthropic. Les nouvelles requêtes concernées sont bloquées.
- Dossier disparu : sélectionne un dossier de projet existant. Un worktree déplacé peut bloquer la reprise d’une conversation.
- Mise à jour indisponible : vérifie le canal et la présence du binaire et de son empreinte sur GitHub.
- Relay reste ouvert : vérifie le comportement de fermeture et la zone de notification.

Pour exécuter les tests hors ligne :

```powershell
.\scripts\prepare.ps1
python -m unittest discover -s tests
```

Ne publie jamais de clé API, de journal privé ou de fichier de projet dans un rapport de bug.
