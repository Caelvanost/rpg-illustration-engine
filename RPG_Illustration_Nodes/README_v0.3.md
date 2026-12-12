# RPG Illustration Nodes — v0.3 beta

Extension locale pour ComfyUI, destinée aux portraits, décors et illustrations narratives fantasy. Aucune connexion réseau ajoutée. Utilise PyTorch fourni avec ComfyUI et les nœuds natifs de CLIP / Hooks. Le workflow compagnon conserve le plugin ComfyUI-Ollama, Crystools et Show Text (pysssss).

## Installation

1. Fermer ComfyUI. Conserver une copie du dossier de la version précédente **en dehors** de `custom_nodes` (éviter les doublons de noms internes).
2. Remplacer `custom_nodes/RPG_Illustration_Nodes/` par le dossier de l'archive. Aucun `pip install` nécessaire.
3. Redémarrer. Rechercher la catégorie `RPG Illustration` : six nœuds doivent être disponibles.
4. Ouvrir le fichier compagnon `RPG_Illustration_Engine_v2.2_beta.json`, sans écraser le workflow original. Il référence les fichiers de modèles/images de l'installation d'origine ; vérifier les sélections après import.

## Nœuds

| Nœud | Entrées / sorties importantes |
|---|---|
| RPG Scene Inputs | Sept booléens, références facultatives, descriptions optionnelles, six noms littéraires et triggers. Les cinq sorties v0.2 sont conservées ; `scene` transmet aussi les noms. |
| RPG Prompt Validator | `raw_json` d'Ollama + `scene` → `validated_json`, `report`. |
| RPG Prompt Builder | `validated_json` + `scene` + négatif de base → positif/négatif global et six positifs individuels. |
| RPG Character Conditioning | CLIP de base, texte positif/négatif, LoRA optionnel, deux forces et négatif additionnel → paire de conditionnements. |
| RPG Regional Conditioning | `scene`, conditionnement global, six paires et six masques optionnels → une paire de conditionnements. |
| RPG ControlNet Switch | Booléen et deux paires (de base / avec ControlNet) → paire sélectionnée. |

### Validation JSON et triggers

Les onze clés gardent un ordre stable, avec des chaînes de caractères. Les champs manquants sont ajoutés, les clés supplémentaires supprimées, les slots désactivés vidés. Le validateur normalise les diacritiques du texte ordinaire (sans le traduire), retire les mentions connues des noms et des triggers, puis réinjecte les triggers exacts uniquement dans leur champ autorisé. Les doublons de tags ordinaires sont supprimés.

### Noms et triggers (v0.3)

Dans le groupe 02, renseigner séparément `Character X - Name` (ex. `Élodie`) et `Character X - Trigger Words` (ex. `elodie`). Les noms des slots actifs sont transmis au VLM et au mapping des images. Le validateur utilise aussi les noms/triggers renseignés des slots inactifs pour repérer les mentions indésirables. Un nom peut rester vide, comme un trigger.

- Les champs `character_name_a` à `character_name_f` sont optionnels et ajoutés à la fin des entrées du nœud. Les anciens workflows v0.2 peuvent rester inchangés, mais la détection des noms différents des triggers demande leur renseignement.
- Les triggers exacts sont conservés au début du champ concerné, même si leur casse ou leurs accents sont inhabituels. Les mentions isolées et les variantes usuelles de casse/accents sont reconnues, y compris dans les phrases. Les correspondances utilisent des limites de mots ; les noms partiels, surnoms non configurés et variantes linguistiques ne sont pas devinés.
- Dans `interaction` et `composition`, une mention d'un personnage actif est remplacée par `figure` lorsque la position anglaise la suit explicitement, sinon par `character A` à `character F` (repère de secours, jamais une position inventée). Le rapport demande de vérifier le sens spatial. Le VLM est invité à produire directement des rôles physiques/spatiaux.
- Les tags régionaux mélangeant plusieurs identités et les tags mal placés dans les autres champs sont écartés. Une mention d'un slot inactif peut donc faire perdre un tag entier. Examiner le rapport si une action disparaît.
- Les identifiants normalisés doivent être distincts entre slots et catégories, même désactivés ; un conflit explicite arrête la validation. Éviter les triggers ou noms identiques à un terme descriptif courant (ex. `elf`, `red`) : le filtrage lexical ne peut pas distinguer systématiquement un nom d'un mot ordinaire.
- Le constructeur revérifie les champs et filtre aussi le négatif global de base. Les négatifs individuels saisis manuellement dans `RPG Character Conditioning` ne sont pas modifiés.
- La normalisation ne traduit pas le français, ne garantit pas ASCII intégral et ne valide pas les identités, la pose, le sens ou les alias non fournis. Le rapport peut signaler une correction qui mérite une reformulation manuelle. Une erreur JSON irrécupérable arrête le workflow.

Le System Prompt du workflow v2.2 a été réorganisé pour supprimer les consignes contradictoires sur les noms et conserver les instructions de composition et de direction artistique.

### Génération

Le workflow compagnon démarre avec `Save Image` en mode Never/mute (mode 2), de façon à exécuter uniquement les sorties texte. Pour tester la génération :

- Choisir une scène fantasy, les slots actifs, leurs références et leurs vrais triggers. Vérifier le JSON et les prompts construits.
- Choisir les LoRA actifs. Les chemins A, B et C sont conservés du fichier fourni ; D à F restent sur `(None)`. Un trigger est considéré actif si son champ texte est renseigné pour un personnage actif ; le vider manuellement si son LoRA est désactivé. Les LoRA de style et d'interaction ne sont pas chargés par cette version ; conserver leurs triggers vides tant qu'ils ne sont pas chargés séparément.
- Les chemins des masques A, B et C enregistrés dans le fichier fourni sont conservés ; D à F restent des points de départ, pas des masques validés. Pour chaque personnage actif d'une scène de groupe, ouvrir son Load Image dans MaskEditor et peindre sa silhouette visible. Blanc = zone active. Ne pas réutiliser un masque d'une autre composition. Les masques vides déclenchent une erreur explicite. Pour un seul personnage, le masque est ignoré sauf si `solo_use_mask` est activé. Pour zéro personnage, seuls les conditionnements globaux sont utilisés.
- Les deux booléens de croquis sont indépendants : `Analyze Sketch with VLM` envoie l'image au VLM ; `Enable ControlNet` utilise le croquis original inversé dans la génération. Laisser ControlNet OFF pour un test sans croquis. Les deux options utilisent le même fichier d'entrée.
- Rétablir `Save Image` en mode Always/normal, et lancer Run. Les nœuds de texte restent disponibles pour le diagnostic. Les dimensions, la seed et les paramètres du sampler restent ceux du workflow fourni (960 × 1056, 30 étapes, CFG 5.5) ; les adapter au format de la composition.

## Limites / validation

- Les tests Python de cette livraison sont CPU. Les appels aux nœuds natifs de ComfyUI sont simulés dans certains tests, et non exécutés sur GPU. Aucun rendu n'a été effectué sur l'installation utilisateur.
- Les 128 configurations d'activation des entrées, les 64 configurations de personnages pour les prompts, les 64 × 2 modes régionaux et les erreurs JSON sont couverts par des tests unitaires. Les cinq nouveaux tests de noms, déclencheurs, accents, collisions et mapping passent également (16 tests au total). Le JSON compagnon a été vérifié structurellement (IDs, liens, types déclarés, absence de cycle), pas chargé dans une instance réelle de ComfyUI.
- Le code Ollama Generate V2 public accepte `images=None`. Vérifier le cas zéro image avec la version installée. Les nœuds lazy évitent le calcul des branches non sollicitées, mais ComfyUI peut encore valider les fichiers des nœuds connectés avant exécution. Garder les sélections valides ou déconnecter les entrées facultatives inutilisées. Une sortie d'aperçu raccordée à une branche désactivée peut la forcer à s'exécuter.
- La compatibilité réelle des hooks natifs, le temps de rendu, le contexte de Qwen3-VL (8192 tokens), la consommation de VRAM et la qualité de six identités restent à vérifier. Les masques n'empêchent pas tout mélange de caractéristiques et ne sont pas générés automatiquement.
- Les IP-Adapter, LoRA globaux de style/interaction, automatisation des masques, retouches et upscale restent hors périmètre.

### Tests locaux

Depuis le dossier parent du package, avec l'interpréteur Python de ComfyUI :

```powershell
python -m unittest discover -s RPG_Illustration_Nodes/tests -v
```

Documentation de référence :
- https://docs.comfy.org/custom-nodes/backend/lazy_evaluation
- https://github.com/Comfy-Org/ComfyUI/blob/master/comfy_extras/nodes_hooks.py
- https://github.com/stavsap/comfyui-ollama/blob/main/CompfyuiOllama.py
