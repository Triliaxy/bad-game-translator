# Guide d’utilisation

[English](user-guide.md) · **Français** · [Retour au README](../README.fr.md)

Vous découvrez BGT ? Commencez par le [démarrage rapide](../README.fr.md#démarrage-rapide). Ce guide vous aide à aller plus loin. Pour le fonctionnement interne, consultez [Architecture](../ARCHITECTURE.md#français).

**Sommaire**

- [Choisir un mode](#choisir-un-mode)
- [Traduire vos fichiers](#traduire-vos-fichiers)
- [Mettre en pause, reprendre et réutiliser](#mettre-en-pause-reprendre-et-réutiliser)
- [Mode Comédie](#mode-comédie)
- [Graine de Chaos](#graine-de-chaos)
- [Reformulation locale](#reformulation-locale)
- [Menus et textes courts](#menus-et-textes-courts)
- [Contrôler les résultats](#contrôler-les-résultats)
- [Partager vos réglages](#partager-vos-réglages)
- [Formats et limites](#formats-et-limites)
- [Options d’installation](#options-dinstallation)
- [Démo en direct](#démo-en-direct)
- [Raccourcis clavier](#raccourcis-clavier)

## Choisir un mode

| Mode | Fonctionnement | Qwen3 requis |
| --- | --- | --- |
| **Standard** | Choisit la traduction la plus probable à chaque passage. C’est le mode le plus stable. | Non |
| **Chaos** | Tire au hasard parmi les mots probables aux passages intermédiaires. | Non |
| **Comédie** | Essaie plusieurs parcours, puis Qwen3 choisit une traduction pour chaque réplique. | Oui |

Un **passage** est une traduction d’une langue vers la suivante. Le retour à la langue finale compte : cinq passages correspondent donc à quatre langues intermédiaires. Choisissez de 1 à 100 passages, ou de 2 à 100 en Comédie. Avec un seul passage, Standard et Chaos traduisent directement.

Par défaut, BGT utilise 5 passages, le français comme langue finale et 24 textes par lot. Il sélectionne **Comédie** si Qwen3 est installé, sinon **Chaos**.

## Traduire vos fichiers

1. **Choisissez la source.**
   - **Dossier RomFS** : ouvrez le dossier `romfs` extrait d’un seul jeu, son parent direct ou l’un de ses sous-dossiers. **Sélection rapide…** propose des dossiers et des langues d’après les chemins. Cliquez sur les lignes pour ajuster la sélection.
   - **Fichiers et archives** : ouvrez un fichier, une archive ou un dossier de textes.
2. **Vérifiez la sélection.** Gardez des fichiers d’une seule langue et écartez les scripts et la configuration. Pour JSON, CSV et TSV, vérifiez la clé ou la colonne qui contient le texte. Cliquez sur **Vérifier et continuer**.
3. **Confirmez vos droits.** BGT vous demande une fois par source si vous pouvez utiliser les fichiers, puis de nouveau avant l’export.
4. **Choisissez les réglages.** Vérifiez la langue source détectée, choisissez la langue finale et le mode, puis cliquez sur **Voir le récapitulatif**.
5. **Testez.** **Tester les exemples** compare quelques originaux à leur traduction.
6. **Exportez.** Lancez le calcul complet, puis cliquez sur **Ouvrir les résultats**.

Chaque export a son propre dossier dans `local/results/` :

| Élément | Contenu |
| --- | --- |
| `export/Bad Game Translator/romfs/` | Le mod, si vous avez choisi **Mod RomFS**. Les chemins sont conservés : `romfs/Data/fr/menu.json` reste dans `Data/fr/menu.json`. |
| `export/patch/` | Les fichiers, si vous avez choisi **Fichiers traduits**. Les chemins sont relatifs à la source choisie. |
| `traductions.json` | Chaque texte original avec sa traduction |
| `bilan.json` | Le bilan de qualité |

BGT n’installe jamais rien dans un jeu. Sauvegardez vos données et vérifiez l’affichage des textes en jeu. Gardez le dossier `local/` privé, car il peut contenir des textes originaux du jeu.

## Mettre en pause, reprendre et réutiliser

- **Pause** prend effet à la fin du lot en cours. **Reprendre** continue le calcul.
- **Après avoir fermé BGT**, sélectionnez les mêmes fichiers et réglages, y compris la graine et le nombre de textes par lot. Les lots terminés sont réutilisés automatiquement.
- **Pour recréer les fichiers sans retraduire**, choisissez **Utiliser une traduction existante** et un fichier `traductions.json` correspondant à vos textes. Laissez la reformulation désactivée pour garder les textes tels quels.

## Mode Comédie

Plusieurs parcours traduisent chaque texte. Qwen3 note ensuite les résultats et en choisit un sans le réécrire.

| Profil | Parcours par texte | Usage |
| --- | --- | --- |
| **Rapide · 1** | 1 Chaos | Un calcul rapide avec un simple contrôle de lisibilité |
| **Équilibré · 3** | 1 stable + 2 Chaos | Un calcul plus court avec un peu de choix |
| **Comédie · 5** | 1 stable + 4 Chaos | Le choix par défaut, aussi utilisé par la démo |
| **Max · 8** | 1 stable + 7 Chaos | Le plus de choix et le calcul le plus long |

Ajouter des parcours augmente surtout la durée et l’espace disque utilisé. Dans **Options avancées**, réglez de 0 à 5 l’importance de l’humour, de la fluidité, de la ressemblance, de l’originalité et de la diversité. Le classement reste subjectif, et la ressemblance compare les mots, pas le sens.

### Garder des noms cohérents

BGT repère les noms récurrents et leur donne le même alias dans tout le jeu. Si Alice devient Aline, Princesse Alice devient Princesse Aline.

| Noms récurrents | Effet |
| --- | --- |
| **Détection et dictionnaire** | Repère les noms et applique vos alias enregistrés |
| **Dictionnaire seul** | Applique tous les alias enregistrés, sans détection |
| **Traduction libre** | Laisse les noms changer d’une réplique à l’autre |

Cliquez sur **Modifier les noms** pour ajouter ou verrouiller un alias, ou en demander un autre. La détection s’appuie sur les majuscules et peut se tromper : vérifiez la liste. Les entrées grisées sont enregistrées, mais ignorées par la détection automatique.

<details>
<summary>Fonctionnement du choix et des noms</summary>

- Qwen3 relit les traductions qui semblent drôles sans voir sa première note, puis compare les finalistes dans les deux ordres. Il peut tenir compte des deux répliques précédentes. Une tournure bancale ou un simple mot étrange peut faire baisser la note.
- **Max · 8** compare jusqu’à trois finalistes. **Rapide · 1** n’organise pas de duel.
- En dessous de huit passages, les nouveaux noms ont droit à des parcours supplémentaires de huit passages : un avec **Équilibré · 3**, trois avec **Comédie · 5** et **Max · 8**. Les répliques gardent le nombre de passages choisi. Les noms enregistrés ne demandent aucun calcul supplémentaire.
- Les traductions de plus de trois mots peuvent inspirer un alias, mais ne sont jamais reprises telles quelles.
- Des repères numériques protègent les noms pendant la traduction. Si un repère est perdu, ajouté ou doublé, la réplique repart de sa dernière version valide. Seules les propositions dans la langue finale avec tous leurs repères peuvent être choisies.
- Si aucune proposition ne convient, BGT peut garder la réplique d’origine avec ses alias. C’est plus fréquent sur les longs parcours.
- Les dictionnaires sont enregistrés dans `local/glossaries/` pour chaque source et couple de langues. Les propositions, notes et votes sont dans `variantes.json`, à côté de l’export.

</details>

## Graine de Chaos

La graine est le nombre qui détermine le parcours des langues et les tirages au hasard. Elle s’affiche dans **Options avancées**.

- **Pour un autre résultat**, cliquez sur **Nouvelle graine**.
- **Pour refaire un calcul**, reprenez la même graine, les mêmes fichiers et les mêmes réglages. Le matériel, les versions logicielles et le nombre de textes par lot peuvent encore changer le résultat.
- **Pour garder un résultat exact**, réutilisez son fichier `traductions.json` sans reformulation.

Pour de nouveaux textes, BGT tire une graine au hasard. S’il retrouve un ancien calcul Chaos des mêmes textes, il propose sa graine pour vous permettre de le reprendre. Les anciens calculs utilisaient 8 textes par lot par défaut.

Avec au moins trois passages et une langue finale autre que l’anglais, l’avant-dernier passage de Chaos se fait toujours vers l’anglais.

## Reformulation locale

En **Standard** et **Chaos**, Qwen3 peut corriger les phrases maladroites après la traduction. Choisissez **Après la traduction → Reformulation locale**, ou **Garder le résultat** pour passer cette étape. Si Qwen3 est installé, la reformulation est présélectionnée pour les nouvelles traductions.

La consigne demande à Qwen3 de garder les idées insolites sans ajouter de blagues. Le sens peut quand même changer : relisez les textes importants. Si une reformulation est invalide, répétitive ou tronquée, BGT garde la traduction. Vous pouvez aussi reformuler une traduction existante en précisant sa langue finale.

## Menus et textes courts

BGT considère comme courts les textes de quatre mots et 48 caractères au maximum, par exemple les boutons et les entrées de menu. Pour certaines écritures sans espaces, la limite est de 12 caractères.

- **Tester les textes courts** en affiche jusqu’à trois.
- Dès deux passages, Standard et Chaos cherchent une variante quand un libellé a très peu changé.
- Avec la **Reformulation locale**, Qwen3 peut aussi proposer une version courte et décalée qui cherche à garder l’action et les nombres.
- En français et en anglais, BGT repère certaines actions inversées et négations perdues.

Sans variante satisfaisante, le libellé d’origine peut rester. Vérifiez le sens et la place disponible en jeu.

## Contrôler les résultats

L’aperçu montre jusqu’à trois phrases complètes, ou des extraits s’il n’y en a pas. Le calcul complet peut donner d’autres traductions, car les textes y sont regroupés différemment.

BGT réessaie jusqu’à trois fois les traductions vides, répétitives ou tronquées. En cas d’échec, il garde la dernière version utilisable, parfois dans une autre langue. Le récapitulatif et `bilan.json` signalent ces cas :

- **Les replis et nouvelles tentatives** montrent où le modèle a eu des difficultés.
- **`hors_cible`** compte les textes restés dans une autre langue.
- **`stats.short`** compte les textes courts modifiés.
- **Les textes ayant atteint la limite de 96 jetons** peuvent être coupés.

Ces contrôles peuvent manquer une répétition ou en signaler une volontaire.

## Partager vos réglages

Dans le récapitulatif, cliquez sur **Copier le code des réglages**. Sur un autre ordinateur, ouvrez vos propres fichiers puis choisissez **Nouvelle traduction → Importer un code**.

Par exemple, `BGT1-fr-fr-5-chaos-8-104729` signifie du français vers le français, cinq passages en Chaos, 8 textes par lot et la graine 104729.

Le code ne contient que des réglages : aucun texte, nom, chemin de fichier ou détail matériel. BGT le copie dans le presse-papiers et n’envoie rien sur Internet.

## Formats et limites

| Format | Contenu pris en charge |
| --- | --- |
| TXT | UTF-8, un texte par ligne |
| JSON | Une clé de texte dans des objets, ou `*` pour un dictionnaire simple |
| CSV et TSV | Une colonne avec en-tête. CSV à virgule ou point-virgule. |
| MSBT | UTF-16LE avec LBL1 et TXT2 |
| SZS / SARC / Yaz0 | Les MSBT contenus dans l’archive, ou un seul MSBT compressé |
| ZIP et Zstandard | ZIP stocké ou Deflate, ou un fichier unique comme `menu.txt.zst` |
| RomFS | Un dossier extrait et lisible. Les formats peuvent être mélangés. |

**Non pris en charge :** les XCI, NSP et autres images de jeu, les archives chiffrées ou imbriquées et les textes intégrés aux images. BGT ne refait pas la pagination des dialogues. La compatibilité dépend de chaque jeu.

**Conservés :** les balises comme `{player}`, `%02d` et `$coin`, les icônes et les commandes MSBT. Si le modèle invente une balise, BGT peut garder le texte d’origine. Vérifiez vous-même les scripts propres au jeu. La mise en forme JSON et les guillemets CSV peuvent changer.

Si les clés JSON ou les noms de colonnes diffèrent d’un fichier à l’autre, traduisez-les dans des sélections séparées.

### Archives SZS et SARC

Dans **Dossier RomFS**, choisissez la racine du jeu extrait, puis une région comme **Français · EUfr** dans **Sélection rapide…**. Pour ouvrir une seule archive, utilisez **Fichiers et archives** avec le format MSBT.

BGT reconstruit chaque archive sous son nom d’origine, conserve les autres ressources et relit le résultat. La taille du fichier peut changer.

<details>
<summary>Limites de taille</summary>

| Élément | Maximum |
| --- | --- |
| Fichiers candidats | 4 096 |
| Entrées de dossier parcourues | 100 000 |
| Fichier seul | 16 Mio |
| Total extrait ou sélectionné | 128 Mio |
| Fichier ZIP | 128 Mio, avec un taux de compression de 200 par entrée |
| Archive SZS / SARC | 4 096 entrées, 1 Mio d’index, 16 Mio avant et après décompression |

</details>

## Options d’installation

**Install.cmd** vous guide dans l’installation. Il peut installer uv, puis demande votre carte graphique et s’il faut inclure Qwen3. Fermez d’abord BGT. Dans l’application, le bouton **Installation** affiche ce qui est installé et peut l’ouvrir pour vous.

Dans PowerShell, ajoutez ces options à `powershell -ExecutionPolicy Bypass -File .\setup.ps1` :

| Option | Effet |
| --- | --- |
| `-Engine CUDA` | NVIDIA, CUDA 12.8 |
| `-Engine ROCm` | Cartes AMD compatibles, ROCm 7.2.1 |
| `-Engine CPU` | Sans carte graphique |
| `-Engine Existing` | Garde la version de PyTorch que vous avez préparée |
| `-Engine Auto` | Par défaut. Garde PyTorch s’il est présent, sinon installe la version CPU. |
| `-WithQwen` | Ajoute Qwen3, environ 8 Go |
| `-CheckOnly` | Vérifie l’installation hors ligne. Ajoutez `-WithQwen` pour inclure Qwen3. |

Pour ajouter Qwen3 plus tard, lancez `powershell -ExecutionPolicy Bypass -File .\setup-rewrite.ps1`, puis redémarrez BGT.

**Si la mémoire manque**, réglez **Textes par lot** entre 1 et 4 dans **Options avancées**, ou utilisez Chaos sans reformulation. Si vous avez plusieurs cartes graphiques, BGT choisit la carte compatible ayant le plus de mémoire.

<details>
<summary>Mesures et contrôle des téléchargements</summary>

- Les chiffres du README sont des estimations avec une marge. Lors d’un essai en Comédie sur une carte AMD avec cinq parcours et 99 textes, PyTorch a réservé jusqu’à 9 Gio. Sur CPU, la mémoire utilisée a atteint 18,9 Gio avec trois textes.
- Les téléchargements viennent d’adresses fixes et sont vérifiés par empreinte SHA-256. Les fichiers du moteur restent dans `local/setup/` et occupent de l’espace supplémentaire.
- Après l’installation, BGT fonctionne hors ligne et sans télémétrie.

</details>

## Démo en direct

La démo nécessite Qwen3, mais aucun fichier de jeu. Elle traduit quatre phrases sur cinq parcours de cinq passages, avec le profil **Comédie · 5**.

1. Choisissez la langue de l’interface, qui est aussi celle des phrases, puis cliquez sur **Lancer la démo**.
2. Sélectionnez un parcours et un passage terminé pour suivre les changements. **Choix du jury** affiche la sélection finale et l’origine de chaque traduction.
3. **Arrêter** interrompt la démo après le lot en cours. **Relancer la démo** utilise une nouvelle graine.

La démo ne modifie ni vos projets ni vos réglages.

## Raccourcis clavier

| Touche | Action |
| --- | --- |
| **Tab** / **Maj + Tab** | Passer d’une commande à l’autre |
| **Espace** | Activer un bouton |
| **←** / **→** | Changer de mode |
| **Échap** | Fermer la fenêtre d’installation ou des noms |
