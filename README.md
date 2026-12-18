# RPG Illustration Engine

## Consolidation Alpha 2 — 15 décembre 2026

**Engine v2.6 alpha 2 / Nodes v0.7 alpha 2 — base fonctionnelle expérimentale.** Les campagnes visage F/FM/FD, mains H/HA/HM/HD, prompts HP et intégration FH sont clôturées sur le cas de référence ; dernière suite CPU utilisateur : 96 tests, OK, 0.300 s avant consolidation du workflow canonique.

Le workflow canonique comprend désormais 141 nœuds et 301 liens : chaîne visage puis mains, second détecteur facial sur la sortie visage, six encodeurs anatomiques, aperçu et sauvegarde finaux facultatifs. Audit structurel effectué : IDs uniques, liens réciproques et types concordants, aucun cycle. Le workflow canonique consolidé n'a pas été chargé/exécuté dans ComfyUI. Les réglages de génération existants sont conservés ; nouveaux Detailers et approbations OFF, protection faciale ON, sorties supplémentaires mutées. Le détecteur mains est désactivé avec mode automatique présélectionné ; YuNet reste à sélectionner localement sur les deux détecteurs, aucun modèle fourni. Les valeurs de référence restent guards 5/10, feather 16, couverture .25, filtre ON, joint_radius .08, min_points 8, box_padding .10, steps16 cfg5 denoise .45 target512 padding .35 ; prompts anatomiques facultatifs OFF. Aucun changement de défaut dans le code Python des nœuds. Les valeurs LoRA non câblées des encodeurs anatomiques sont à synchroniser avec leurs encodeurs d'origine.

Migration unique pour workflow personnel Alpha 2 possédant déjà la branche visage : fermer ComfyUI, mettre à jour le dépôt, exécuter `py -3 .\scripts\consolidate_alpha2_v7.py "CHEMIN_WORKFLOW_PERSONNEL.json"` puis synchroniser les custom nodes avec le script local habituel. Le script compose les migrations historiques en mémoire, écrit une seule fois atomiquement, sans copie permanente ; un graphe déjà intégré reconnu est conservé. Les approbations de mains sont remises à vide et leur Detailer OFF seulement lors de l'intégration initiale. Un workflow plus ancien sans branche visage nécessite sa migration historique ; configurations partielles ou personnalisées incompatibles peuvent être refusées. Script consolidé non exécuté dans un environnement Python lors de cette consolidation. Ne pas remplacer un workflow personnel par le canonique.

Limites : faux positifs YuNet, attribution des mains superposées, ratios des masques, efficacité anatomique modeste, identité exacte hors masque et VRAM combinée non mesurées, couverture réelle de zéro à six personnages non démontrée. Les 96 tests ne couvrent pas spécifiquement le graphe ni l'encodage anatomique. Aucune campagne supplémentaire demandée, aucun test CPU ajouté, aucune donnée privée publiée. Prochain chantier proposé : inpainting régional comme socle du Character Replacement, puis IP-Adapter régional et consolidation du mode texte. Ne pas assimiler cette consolidation à une version finale.

Moteur local d’illustration fantasy pour ComfyUI, conçu pour des scènes de jeu de rôle de zéro à six personnages. Version actuelle : **workflow v2.6 alpha 2 / custom nodes v0.7 alpha 2** ; base graphique v2.5 bêta conservée.


## v0.7 alpha 2 / Engine v2.6 alpha 2 — masques et retouche faciale expérimentale

### Bilan de consolidation — 14 décembre 2026

Validation fonctionnelle du 14 décembre 2026 : F1–F8, FM1–FM5 et FD1–FD6 exécutés sur un cas à trois personnages ; 70 tests CPU réussis avant cette consolidation. FM5 retire 418 pixels isolés sans changer A/B ; FD5 : 17,805 s pour trois retouches, pic GPU global échantillonné 7 152 / 16 376 Mio (base potentiellement en cache). FD6 : disabled_or_no_approval, aucune retouche, égalité visuelle seulement. Réglages initiaux révisés : guards 5/10, feather 16, couverture .25, filtre ON, denoise .45, steps 16, CFG 5, taille 512, padding .35. Correction plus visible à .45 mais qualité non garantie. Détecteur, builder, detailer et approbations restent OFF par défaut. Limites : alignement, microdétails, hooks LoRA non isolés, égalité exacte hors masque non mesurée en réel, couverture 0–6 et pipeline à froid non validés. Version alpha 2 conservée.

Les workflows personnels existants conservent leurs widgets enregistrés : ajuster manuellement les quatre valeurs si souhaité. Aucune migration obligatoire ni activation automatique.

### Alpha 2 — correctif FM5 (filtrage des fragments isolés)

Les tests FM3 ont montré qu'augmenter les marges peut réduire la couverture sans supprimer une région parasite isolée. Le builder dispose désormais de `filter_components` (True par défaut, y compris si absent d'un ancien prompt). Après érosion et exclusion des voisins, il conserve la plus grande composante 8-connexe dans la boîte du visage, sans combler de trous ni ajouter de pixels. En cas d'égalité, la première composante rencontrée en ordre ligne/colonne est retenue. L'adoucissement et le seuil de couverture sont appliqués après ce filtrage. OpenCV, déjà utilisé par YuNet, suffit ; aucun nouveau modèle.

Le rapport indique `filter_components`, `component_count` (null si désactivé) et `removed_component_pixels` pour chaque région éligible. Ce sont des comptes de pixels du masque dur, avant feather. Le toggle OFF restitue le comportement précédent. La plus grande composante n'est pas nécessairement un visage : une main connectée au visage ou un masque mal aligné reste une limite. Revue visuelle obligatoire avant approbation.

Workflow alpha 2 existant : fermer ComfyUI puis `py -3 .\scripts\enable_face_component_filter.py "CHEMIN_WORKFLOW_PERSONNEL.json"`. Le script ajoute uniquement le widget, conserve les réglages/connexions, remplace atomiquement le fichier sans sauvegarde et ne fait rien s'il est déjà migré. La migration depuis alpha 1 et le workflow canonique incluent également le toggle.

FM5 : comparer OFF puis ON sur la même image, edge_guard=5, neighbor_guard=10, feather=8, min_coverage=.25 (compromis provisoire, pas de modification des valeurs historiques par défaut). Garder le Face Detailer désactivé et toutes les approbations à False. Vérifier la disparition des fragments, la couverture et les diagnostics ; les seuils restent à tester sur d'autres compositions. Tests synthétiques ajoutés ; FM5 validé sur le cas de référence, voir bilan ci-dessus.


La campagne F1–F8 a validé sur une illustration à trois personnages la détection, les seuils, le refus des doublons et ambiguïtés et la désactivation à chaud. YuNet a pris environ 0,4–0,5 s par exécution à image en cache (temps total, non isolé). Le recouvrement régional ne garantit pas la précision pixel par pixel ; F8 montre des débordements aux frontières. La valeur proposée pour max_side passe à 2048 (plafond, pas un upscale) sur les nouveaux nœuds et le modèle public ; les migrations préservent les valeurs locales.

- Nouveau **RPG Regional Face Mask Builder**, qui produit deux aperçus (masques régionaux en couleurs et alpha de retouche), un plan et un rapport. Intersection boîte/masque propre, érosion, exclusion des masques voisins dilatés et des boîtes non assignées, feather borné à la zone autorisée, rejet des zones trop petites et des doublons. Les masques restent des approximations, pas une segmentation faciale.
- Nouveau **RPG Regional Face Detailer**, opt-in, approbation indépendante A–F ; échantillonnage séquentiel des crops à partir de la même image de base avec les conditionnements LoRA/CLIP propres au slot, modèle/VAE natifs, latent noise mask et composite local. Aucun ControlNet pleine image réappliqué au crop. Les pixels hors alpha sont conservés par construction du composite ; la protection réelle des voisins dépend de la précision des masques. La liaison du plan à l'image et aux masques de détection est contrôlée par empreinte locale. Ne pas modifier le seed ni les entrées après revue sans revoir les overlays.
- Le Save Image original est inchangé ; un second Save Image, un aperçu et un rapport des retouches sont mutés par défaut. Le builder et le detailer sont désactivés et les six approbations sont False par défaut.
- Debug Markdown : option supplémentaire include_detailers (False par défaut) pour inclure les rapports de détection, masques et retouches. Ce choix peut demander un rendu/sampling amont ; enable_debug=False conserve l'export désactivé.
- Migration alpha 1 : `py -3 .\scripts\add_face_detail_v7.py "CHEMIN_WORKFLOW_PERSONNEL.json"`. Copie `- face-detail-alpha2.json`, original non écrasé. Avant migration, retirer toute branche de test temporaire et reconnecter les vrais masques au détecteur. Les modèles et réglages locaux restent inchangés.
- Premier test : activer le détecteur YuNet et le builder, laisser le detailer et toutes les approbations OFF ; démuter seulement les deux previews de masques et le rapport du builder. Valeurs initiales edge_guard=5, neighbor_guard=10, feather=16 (pixels du rendu), min_coverage=.25. Vérifier les frontières sur l'image réelle. Ne pas activer les retouches tant que les overlays ne sont pas validés.
- Après validation des overlays : un seul slot approuvé à la fois pour les premiers essais, 512 px côté long du crop, 16 steps, CFG 5, denoise .45, padding .35 ; comparer avant/après, préserver les autres régions et mesurer VRAM. Aucun gain de fidélité ni budget GPU garanti.

Validation : nouveaux tests CPU ajoutés (masks, composite, sélection, debug, échantillonnage simulé), non exécutés dans cet environnement ; graphe public vérifié structurellement. La suite CPU historique, la migration réelle, les retouches GPU et la couverture de 0 à 6 personnages restent à tester. Hand Detailer et inpainting manuel restent futurs. Aucun média ou diagnostic privé ajouté au dépôt.

## v0.7 alpha 1 / Engine v2.6 alpha 1 — détection régionale des visages

Première étape expérimentale des Regional Detailers : **détection et aperçu uniquement**, aucune retouche et aucun changement de l'image enregistrée. YuNet (OpenCV FaceDetectorYN, CPU) détecte des boîtes, pas des identités biométriques. Association spatiale aux masques des slots actifs, par couverture moyenne et marge entre les deux meilleurs scores ; détections ambiguës, multiples pour un slot ou sans correspondance laissées non assignées. Solo sans masque : une seule détection requise. Zéro slot : aucun calcul détecteur. Les masques sont redimensionnés sur le canvas complet ; vérifier l'alignement, notamment si les ratios diffèrent. Aucune extrapolation des visages masqués.

- Installer un poids ONNX YuNet compatible avec OpenCV (nom proposé : `face_detection_yunet_2023mar.onnx`, source officielle https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) dans `ComfyUI/models/face_detection/` (répertoire models configuré). Aucun téléchargement ni installation automatique ; OpenCV avec FaceDetectorYN est requis uniquement à l'activation. Choisir un poids de confiance. La fiabilité sur illustrations stylisées reste à mesurer.
- Importer le modèle public ou migrer une copie personnelle v2.5 : `py -3 .\\scripts\\add_face_preview_v7.py "CHEMIN_WORKFLOW_PERSONNEL.json"`. Le script écrit une nouvelle copie `- face-preview.json` sans écraser l'original, conserve Save Image et les contrôles existants. Refuse les graphes incompatibles.
- Dans le groupe Regional detailers, choisir le poids YuNet dans le menu `model_name` (liste des fichiers ONNX directement dans `models/face_detection`, sans sous-dossiers ; les autres architectures ne sont pas prises en charge). `(None)` permet de laisser le module désactivé sans modèle installé. Après ajout d'un poids, actualiser la page ou redémarrer ComfyUI. Passer enabled à True, démuter Preview Image et Face report. Save Image peut rester muté ; l'aperçu demande alors une image décodée et peut lancer le rendu de base. Vert = slot attribué ; orange = à vérifier, pas de correction. Le rapport donne les boîtes en pixels, scores, recouvrements, slots manquants et avertissements. Le rapport n'est pas encore intégré au Markdown.
- Réglages initiaux : confidence .65, overlap .50, margin .15, max_side 1024. Désactivé par défaut, aperçus mutés ; aucun modèle chargé ni demande d'image par ce module quand désactivé. L'image de base reste inchangée.

Tests CPU de la nouvelle logique ajoutés avec détecteur simulé ; non exécutés dans cette session. Graphe public vérifié structurellement. La suite CPU v0.6 reste à exécuter (clonage réseau impossible depuis le conteneur). Validation réelle du détecteur, association, migration et compatibilité OpenCV en attente. Face Detailer, Hand Detailer et inpainting ne sont pas livrés. Ne pas publier les images, profils ou rapports privés.

## v0.6 bêta / Engine v2.5 — Contrôle graphique modulaire

Le workflow canonique contient quatre étages ControlNet chaînés, quatre nœuds `RPG Control Map` et un `RPG ControlNet Preset`. Les LoRA régionaux, le VLM et les onze champs restent inchangés. Tous les contrôles sont désactivés dans le modèle public, preset Custom ; choisir les modèles locaux avant activation. Les cartes partent du croquis original, indépendamment de l'analyse VLM. Le mode **manual** accepte une carte déjà préparée sans inversion ; connecter `manual_map`. Les aperçus natifs sont mutés par défaut pour ne pas déclencher des préprocesseurs inutiles ; réactiver individuellement un Preview Image pour examiner une carte avec Save Image muté, puis le remuter si souhaité. Les sorties de carte ne sont pas nécessaires quand l'étage est désactivé.

| Preset | Scribble | Lineart | Depth |
|---|---|---|---|
| Custom | Réglages des nœuds | Réglages des nœuds | Réglages des nœuds |
| Scribble Only | 1.0 / fin .85 | OFF | OFF |
| Depth Only | OFF | OFF | 1.0 / fin 1.0 |
| Scribble + Lineart | 1.0 / fin .85 | .30 / fin .85 | OFF |
| Depth + Lineart | OFF | .30 / fin .85 | 1.0 / fin 1.0 |
| Disabled | OFF | OFF | OFF |

Début 0 pour les presets ; OpenPose OFF sauf réglage Custom. Les presets remplacent activation/force/fenêtre uniquement ; ils ne changent pas les widgets, le modèle, le mode ou la carte. Custom retrouve les valeurs individuelles (les quatre toggles intégrés aux Optional ControlNet sont utilisés). Utiliser Xinsir SDXL Scribble/OpenPose/Depth et MistoLine Rank 256 avec les cartes correspondantes, sous réserve de compatibilité de la version installée. Les modèles ne sont pas fournis. Automatique : Scribble = inversion native du croquis ; Lineart = Realistic, Coarse, Anime ou AnyLine ; Depth = Depth Anything V2 relatif (Base par défaut, Large disponible) ; OpenPose = DWPose global. Les préprocesseurs non Scribble nécessitent `comfyui_controlnet_aux`, résolu uniquement à l'exécution ; le plugin peut télécharger ses propres poids au premier usage. Sans ce plugin, modes manuel et Scribble restent utilisables. Installer et vérifier les dépendances avant activation.

OpenPose régional expérimental : sélectionner `mode=regional` sur la carte OpenPose, connecter la scène et les masques A–F ; seules les silhouettes actives sont traitées, à leur position originale sur fond blanc. Vérifier les masques alignés (même ratio), puis les cartes. Fusion screen des images sur fond noir, comme le prototype R3 ; pas de fusion des keypoints, recadrage, édition ou filtrage de confiance dans cette livraison. Réglages R1 : YOLO-NAS M, 384 ONNX, 1024, corps/mains/visage, adaptation Xinsir activée. La détection ne reconstitue pas les membres occultés.

Le Markdown opt-in ajoute une section **Graphics configuration (submitted)** : paramètres du graphe API soumis, noms des modèles, sampler/seed, dimensions, LoRA et négatifs supplémentaires, contrôles et sources de cartes, valeurs effectives calculables des presets. Les liens non résolus sont indiqués comme références. Ce n'est pas une trace d'exécution GPU : les nœuds peuvent être en cache, non exécutés ou contournés ; les applications natives réussies sont annoncées dans la console. L'export n'impose pas de génération et ne contient pas d'images ni de poids. Le rapport est local et peut contenir des chemins, noms de ressources ou prompts privés : ne pas le versionner.

Tests manuels sur un seul croquis générique à trois personnages / seed fixe : Scribble conserve la composition ; DWPose régional améliore la détection mais OpenPose n'a pas montré de gain anatomique clair ; Scribble + Lineart et Depth + Lineart sont deux références provisoires, Depth seul a également conservé la composition après correction d'un essai où Scribble était resté activé. Les cartes Base/Large étaient proches. Les mains partiellement masquées ne sont pas en soi des défauts à corriger. Aucune généralisation à d'autres scènes. Validation fonctionnelle v2.5 clôturée le 13 décembre 2026 sur un cas à trois personnages : presets Scribble + Lineart et Depth + Lineart, cartes automatiques et Lineart manuel, cartes DWPose globales et régionales, Custom/Disabled, export Debug optionnel et nettoyage personnel vérifiés. Scribble Only en session froide : 188,38 s au total, ~99 s de sampling (30 étapes), pic GPU observé 14 979 / 16 376 Mio (91,5 %), température maximale 69,41 °C ; aucune erreur mémoire pendant cette génération. Échantillonnage global GPU à environ 1 Hz, pas une mesure exclusive de ComfyUI. Seule l'application de Scribble est enregistrée ; absence de traces des autres préprocesseurs, sans instrumentation exhaustive. Suite CPU complète depuis réussie (70 tests avant consolidation) ; couverture 0–6, autres scènes et budgets mémoire multi-ControlNet à étendre. Le moteur reste en bêta. Voir la roadmap pour les retouches régionales séquentielles prévues en v2.6. Pas de nouveau téléchargement automatique par RPG Nodes lui-même.

Pour un workflow personnel v2.4.1, sauvegarder une copie et utiliser le script `scripts/migrate_controlnet_v6.py` (voir son aide et limites) ou importer le modèle public et reporter les réglages privés. Ne jamais écraser le workflow personnel.

## Architecture

Portraits → analyse d’identité individuelle (cache RAM) ; croquis → analyse indépendante des vêtements, poses et composition ; récit + direction artistique + analyses → synthèse textuelle → validation JSON → prompts régionaux → LoRA Hooks et masques → ControlNet facultatifs → SDXL.

Les portraits servent à l’identité, le croquis et les instructions de scène aux tenues et aux postures. Les identifiants LoRA exacts sont isolés dans leurs champs régionaux. Le moteur Ollama est local (HTTP loopback uniquement), avec schémas JSON, retries bornés et diagnostics. Aucun service cloud n’est requis.

## v0.5 bêta — fiabilité des prompts

Dans `RPG Prompt Synthesis`, deux réglages facultatifs sont disponibles :
- `identity_preservation` : `concise` conserve la synthèse historique ; `strict` reprend directement les faits permanents renseignés, avant normalisation et isolation des triggers. Sans faits, la synthèse reste utilisée. Le mode strict ne complète pas automatiquement un profil incomplet ; le mode manuel conserve son fonctionnement.
- `include_spatial_roles` : ajoute aux prompts régionaux les rôles visuels validés lexicalement, sans déduire leur position de l'ordre des slots. Les rôles absents, invalides ou dupliqués sont signalés ou écartés.

Le nouveau workflow v2.4 active `strict` et les rôles spatiaux. Les anciens workflows gardent les valeurs de compatibilité `concise` et `false` en l'absence des réglages. Sauvegarder les workflows personnalisés sous un nom distinct et régler ces deux champs sur le nœud existant après mise à jour ; les connexions et le moteur graphique ne changent pas.

L'analyse du croquis ajoute `visibility_*`, `contacts_*` et `uncertainty_*` pour chaque slot actif. Les ambiguïtés sont rapportées dans les diagnostics ; la synthèse reçoit la consigne de ne pas transformer une hypothèse en détail de pose. Les onze clés finales restent inchangées. Ce guidage ne garantit pas la véracité des observations ni l'anatomie. Le validateur écarte les marqueurs d'absence isolés sans supprimer les descriptions utiles d'occlusion ni les triggers exacts. L'analyse d'identité écarte les accessoires supposés dans le champ `essential_accessories` ; les accessoires permanents doivent être renseignés dans les faits.

Validation : 34 tests unitaires CPU réussis (dont 4 nouveaux), avec réponses VLM et opérations ComfyUI simulées. Les 107 nœuds, 156 liens et 14 groupes sont conservés ; liens vérifiés dans les deux sens et absence de cycle. La v0.4 a été testée en conditions réelles sur un cas à trois personnages ; la v0.5 a depuis été validée sur un cas réel à trois personnages. Aucun nouveau modèle ni dépendance. Cache disque, Multi-ControlNet avancé et detailers restent à développer.

## v0.5.1 / Engine v2.4.1 — Export Markdown des diagnostics

Le nouveau nœud `RPG Debug Markdown` possède un interrupteur `enable_debug` (désactivé par défaut). Le workflow public le précâble aux neuf sorties de diagnostic existantes : analyses et rapports d'identité/croquis, détails et rapport de synthèse, JSON validé, rapport de validation, prompts régionaux et négatif partagé.

Quand il est activé, il écrit un fichier UTF-8 horodaté et unique dans le sous-dossier `RPG_Debug/` du répertoire de sortie configuré de ComfyUI. La sortie `report_path` et la console indiquent le chemin. Les valeurs sont recopiées sans réanalyse ; les résultats peuvent provenir du cache ComfyUI. L'export est indépendant de Save Image et ne nécessite pas de rendu GPU, mais il dépend de la réussite des étapes texte. Il n'inclut ni image, ni workflow, ni les négatifs supplémentaires propres à chaque LoRA (non présents dans le rapport régional existant).

Désactivé, le nœud ne demande pas ses entrées paresseuses et n'écrit rien. Les affichages Show Text existants et la génération continuent de fonctionner indépendamment. Les rapports restent locaux et peuvent contenir des données privées : ne pas les committer, vérifier avant partage.

Pour ajouter l'export à un workflow personnel v2.3/v2.4, depuis la racine du dépôt :

```powershell
py -3 .\scripts\add_debug_export.py "C:\chemin\Workflow personnel.json" --enable
```

Le script accepte le format JSON UI avec liens classiques, identifie les cinq nœuds sources par type et port, et crée un nouveau fichier `Workflow personnel - Debug.json` sans écraser l'original ou une copie existante. Il refuse les sources manquantes ou ambiguës. Ouvrir la copie dans ComfyUI après redémarrage ; le nœud se trouve sous les autres nœuds. Sans `--enable`, l'export reste désactivé. Les réglages graphiques et connexions existantes sont conservés.

Six nouveaux tests CPU d'export et migration exécutés avec succès, dont écriture UTF-8, fichiers distincts, absence d'écriture quand désactivé, entrées manquantes et vérification des liens ; migration aussi vérifiée sur un workflow v2.3 local. Graphe public : 108 nœuds, 165 connexions, 14 groupes. Les tests de la version précédente n'ont pas été relancés pour ce correctif. L'export et sa désactivation ont été vérifiés en conditions réelles (V4 : aucun Markdown produit).

## Organisation

- `RPG_Illustration_Nodes/` : extension Python, documentation, changelog et tests.
- `Workflows/RPG Illustration Engine.json` : workflow ComfyUI v2.5, modèle neutralisé.
- `AGENTS.md` : contexte technique et règles de contribution pour les agents IA.

## Installation

1. Installer ComfyUI et Ollama ; dans Ollama, disposer du modèle `qwen3-vl:8b-instruct` (`ollama pull qwen3-vl:8b-instruct`). Démarrer le serveur local.
2. Copier `RPG_Illustration_Nodes/` dans `ComfyUI/custom_nodes/`. Sauvegarder une éventuelle ancienne version en dehors de ce dossier. Redémarrer ComfyUI.
3. Le workflow utilise également les primitives Crystools, Show Text (`pysssss`) et `JsonExtractString` (vérifier le fournisseur du nœud dans ComfyUI Manager). Le client v0.4 ne nécessite plus le plugin ComfyUI-Ollama. Aucun paquet Python supplémentaire au-delà de ComfyUI, PyTorch et Pillow pour les nœuds RPG.
4. Importer `Workflows/RPG Illustration Engine.json`. Remplacer les références `example.png` par un fichier local valide dans chaque Load Image ; même une branche inactive peut être validée par ComfyUI. Aucun portrait, masque, poids ou checkpoint n’est fourni. Sélectionner un checkpoint Illustrious XL/SDXL et, si nécessaire, les LoRA et ControlNet compatibles installés localement.
5. Tester les sorties texte avant le rendu : un profil manuel générique est prérempli en A, les autres slots et contrôles visuels sont désactivés. `Save Image` est en mode mute. Pour utiliser plusieurs personnages, sélectionner leurs profils, noms, triggers et LoRA, dessiner les masques de chaque silhouette, vérifier les prompts puis réactiver `Save Image` (Ctrl+M).

Réglages initiaux : portraits 512 px, croquis 1024 px, Ollama 16384 tokens de contexte / 4096 de sortie ; génération 960 × 1056, 30 étapes, CFG 5.5, dpmpp_2m / karras. Ces valeurs sont expérimentales. Les quatre ControlNet sont précâblés avec préparation facultative des cartes ; sélectionner les modèles compatibles avant activation. Voir [la documentation de l’extension](RPG_Illustration_Nodes/README.md).

## Tests et limites

Depuis la racine, avec Python/PyTorch/Pillow disponibles :

```sh
python -m unittest discover -s RPG_Illustration_Nodes/tests -v
```

Les 70 tests unitaires CPU réussis avant consolidation couvrent notamment les combinaisons de slots, les schémas JSON, le cache et le routage simulé. Le workflow est une bêta : v0.4 testée sur un cas réel à trois personnages ; v0.5 testée sur un cas réel ; v0.6 validée fonctionnellement sur un cas à trois personnages ; suite CPU exécutée ; couverture élargie à valider. Les LoRA peuvent conserver des biais vestimentaires ; le guidage spatial ne garantit pas l’anatomie. IP-Adapter, Hand Detailer et upscale restent des pistes futures ; Face Detailer expérimental livré. Le dépôt ne contient pas les ressources privées ni les poids de modèles.

Migration v2.4.1 (layout canonique, IDs conservés) : `py -3 .\\scripts\\migrate_controlnet_v6.py "C:\\chemin\\Workflow personnel.json"`. Crée une copie `- v2.5.json`, conserve les cartes branchées en mode manuel et les anciens réglages en Custom. Le nettoyage retire uniquement les anciens nœuds sans consommateur et conserve les cartes manuelles encore connectées. Le script refuse les dispositions incompatibles ; sauvegarder et vérifier les réglages avant sampling. Migration personnelle et conservation des réglages vérifiées en conditions réelles ; tests automatisés à exécuter.

### Nettoyage du workflow v2.5

Le groupe Multi-ControlNet réunit le preset, les quatre étages avec leurs toggles, les cartes et leurs aperçus. Pour une copie personnelle déjà migrée : `py -3 .\\scripts\\cleanup_controlnet_v6.py "CHEMIN_WORKFLOW_PERSONNEL.json"`. Une nouvelle copie `- cleaned.json` est créée sans écraser l'original. Les anciens nœuds Apply/Loader sont retirés uniquement s'ils n'ont plus de consommateur ; l'inversion reste si elle alimente une carte manuelle. Le booléen Scribble historique, s'il est autonome et exclusivement connecté à Scribble, est reporté dans son widget intégré. Les autres paramètres et connexions sont conservés. Le nettoyage ne change pas la force Scribble : en Custom, régler le nouveau nœud sur 1.00 pour reproduire M5. Le script de migration appelle aussi ce nettoyage. Validation structurelle du modèle public effectuée ; nettoyage personnel vérifié dans les rapports réels. Tests automatisés du script à exécuter.

### AA1 — Attribution anatomique du corps (diagnostic expérimental)
`RPGAnatomicalAssignment` attribue prudemment les squelettes DWPose aux slots A–F en exploitant les visages déjà détectés et les masques de région. L'outil ne modifie **ni** les attributions visage/main, **ni** les retouches : il produit uniquement un rapport local. Il ne crée jamais de membres absents et s'abstient en cas d'ambiguïté.

Dans le workflow canonique, la branche AA1 est déjà câblée mais désactivée. Dans un workflow personnel antérieur, synchroniser les nœuds, arrêter ComfyUI puis appliquer localement `python scripts/add_anatomical_assignment_aa1.py "chemin/vers/workflow.json"`; la migration atomique est idempotente et ne remplace pas les réglages existants. Redémarrer ComfyUI et recharger le workflow. Pour un essai AA1, régler Hand Detector en mode `automatic` avec `body_for_assignment=True`, activer `RPGAnatomicalAssignment` et exporter le rapport `anatomical_assignment_report` dans le ZIP diagnostic. Garder les Face et Hand Detailers désactivés pour cette validation, et conserver les autres réglages graphiques. Si le rapport indique `body_pose_not_enabled` ou n'identifie aucun corps, vérifier la sortie DWPose avant d'ajuster les seuils. Les points anatomiques sont conservés seulement dans la donnée interne de ce calcul, pas dans le JSON du rapport. Aucune image n'est envoyée sur GitHub.
