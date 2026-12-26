<img src="assets/icon.svg" width="56" height="56" alt="">

# Bad Game Translator

[English](README.md) · **Français**

Faites passer les textes d’un jeu par plusieurs langues et découvrez ce qu’il en reste au retour. Bad Game Translator (BGT) fonctionne sur votre ordinateur, affiche un aperçu et crée des fichiers de remplacement sans toucher aux originaux. L’interface est disponible en français et en anglais.

> Utilisez uniquement des contenus de jeu que vous avez le droit de copier, traduire et modifier. BGT ne fournit ni jeu, ni clé, ni moyen de déchiffrement. [Droits et utilisation responsable](LEGAL.md#français)

## Démarrage rapide

Il n’y a pas encore de version prête à télécharger. Une seule commande installe tout et compile l’application.

### 1. Vérifier son ordinateur

Il vous faut Windows 10 ou 11 en 64 bits et une connexion Internet pour l’installation. Choisissez une version selon votre matériel :

| Version | Contenu | Avec un GPU | Sans GPU |
| --- | --- | --- | --- |
| **Complète** | Tous les modes, dont Comédie et la démo en direct | 16 Go de RAM, 12 Go de VRAM | 32 Go de RAM, très lent |
| **Légère** | Modes Standard et Chaos | 8 Go de RAM, 4 Go de VRAM | 8 Go de RAM |

Prévoyez environ 25 Go d’espace disque pour la version complète. Ces chiffres sont des estimations.

### 2. Installer uv

[uv](https://docs.astral.sh/uv/) installe Python et les dépendances à votre place. Ouvrez PowerShell et lancez :

```powershell
winget install --id=astral-sh.uv -e
```

**Fermez ensuite PowerShell** pour que la prochaine fenêtre trouve uv.

### 3. Télécharger BGT

Sur la [page du projet](https://github.com/Triliaxy/bad-game-translator), sélectionnez **Code → Download ZIP**. Décompressez l’archive dans un dossier accessible en écriture, par exemple Documents.

### 4. Compiler

Ouvrez le dossier décompressé, celui qui contient `setup.ps1`. Faites un clic droit dans une zone vide puis **Ouvrir dans le Terminal**, ou tapez `powershell` dans la barre d’adresse de l’Explorateur. Lancez la commande adaptée à votre carte graphique :

```powershell
# NVIDIA
powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Engine CUDA -WithQwen

# AMD (carte compatible ROCm)
powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Engine ROCm -WithQwen

# Sans carte compatible
powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Engine CPU -WithQwen
```

Pour la version légère, retirez `-WithQwen`. La version complète télécharge environ 10 Go de modèles, plus les dépendances. L’installation est terminée quand `OK - Lancez / Start BadGameTranslator.exe` s’affiche.

### 5. Lancer

Double-cliquez sur **BadGameTranslator.exe** ou lancez :

```powershell
.\BadGameTranslator.exe
```

Laissez le `.exe` dans ce dossier, car il a besoin des fichiers qui l’entourent. BGT fonctionne désormais hors ligne.

## Première traduction

Avec la version complète, cliquez sur **Lancer la démo** pour voir BGT à l’œuvre sans fichier de jeu. Pour traduire vos propres textes :

1. Choisissez **Dossier RomFS** pour un jeu déjà extrait, ou **Fichiers et archives** pour des fichiers isolés. Sélectionnez vos textes et cliquez sur **Vérifier et continuer**.
2. Dans **Nouvelle traduction**, choisissez les langues et le mode, puis cliquez sur **Voir le récapitulatif**.
3. Cliquez sur **Tester les exemples** pour un aperçu, puis sur **Traduire et créer le mod** ou **Traduire et exporter**.
4. Cliquez sur **Ouvrir les résultats**. Sauvegardez les données de votre jeu avant d’installer vous-même les fichiers.

BGT lit les formats TXT, JSON, CSV, TSV, MSBT, SZS/SARC et ZIP. Il n’ouvre pas les XCI, NSP et autres images de jeu. [Voir les formats et limites](docs/user-guide.fr.md#formats-et-limites)

## En cas de problème

| Problème | Solution |
| --- | --- |
| `uv missing` | Ouvrez une nouvelle fenêtre PowerShell et réessayez. |
| L’installation a été interrompue | Relancez la même commande. Les téléchargements terminés sont conservés. |
| Mémoire insuffisante | Réduisez **Textes par lot** dans **Options avancées**, ou utilisez Chaos sans reformulation. |
| L’application ne démarre pas | Lancez `.\.venv\Scripts\python.exe -X utf8 app.py` pour afficher l’erreur. |

## En savoir plus

- [Guide d’utilisation](docs/user-guide.fr.md) : modes, graines, noms, menus, formats et limites
- [Architecture](ARCHITECTURE.md#français) : fonctionnement de BGT
- [Contribuer](CONTRIBUTING.md#français) : environnement de développement et tests

Le code de BGT est publié sous [licence MIT](LICENSE.md). Les contenus des jeux ont leurs propres conditions d’utilisation.
