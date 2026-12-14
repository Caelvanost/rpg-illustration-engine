# RPG Illustration Nodes v0.7 alpha 2

Extension locale ComfyUI pour des illustrations fantasy/RPG. Workflow associé : `Workflows/RPG Illustration Engine.json`.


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

## Installation

1. Fermer ComfyUI et sauvegarder le dossier existant `RPG_Illustration_Nodes` hors de `custom_nodes`.
2. Extraire le dossier `RPG_Illustration_Nodes` de cette archive dans `custom_nodes` (éviter les dossiers imbriqués du même nom).
3. Démarrer Ollama avec le modèle local déjà installé, puis ComfyUI. Ouvrir le nouveau workflow JSON.
4. Ne pas supprimer les anciennes versions du workflow. Les six types de nœuds historiques restent enregistrés pour leur compatibilité.

Pas de paquet Python supplémentaire : Python standard, PyTorch et Pillow (déjà utilisés par ComfyUI). Le nouveau client utilise uniquement une URL HTTP loopback, sans proxy ni redirection. Il ne fait pas appel au plugin ComfyUI-Ollama. Il ne télécharge aucun modèle. Utiliser un modèle réellement installé localement ; le serveur Ollama lui-même reste responsable de son exécution.

## Architecture de base (v0.4)

- `RPG Scene Inputs (Split)` : six slots A–F, références optionnelles, portraits et croquis séparés ; `image_size` = taille des portraits (512), `sketch_image_size` = taille du croquis (1024), sans déformation (marges blanches). Le ControlNet conserve l'image originale.
- `RPG Character Profile` (six exemplaires) : `automatic` = analyse du portrait avec des faits physiques facultatifs ; `manual` = texte d'identité directement repris, sans envoi du portrait ni appel Ollama d'identité. Saisir les faits et overrides en tags anglais. Les valeurs sont enregistrées dans le JSON du workflow ; ne mettre dans `identity` que les caractéristiques permanentes.
- `RPG Identity Analyzer` : un appel indépendant par portrait actif, uniquement sur l'identité, sans narrative/croquis ; cache RAM borné à 64 analyses, clé calculée sur le PNG préparé, les faits, le modèle, les paramètres et le prompt. `cache_revision` change la clé (utile après modification des poids d'un modèle portant le même nom). Le cache ne survit pas à un redémarrage ; pour réutiliser une identité vérifiée entre sessions, recopier les tags dans un profil `manual` et sauvegarder le workflow.
- `RPG Sketch Analyzer` : un appel uniquement sur le croquis, noms/slots et récit pour l'association ; champs séparés `role`, `clothing`, `accessories`, `pose`, `expression` par slot et informations globales. Pas de portrait en entrée de cet appel. Si le croquis est désactivé, aucun appel.
- `RPG Prompt Synthesis` : un appel texte seul ; fusionne les observations et le récit. Produit un JSON intermédiaire détaillé et assemble déterministement les onze champs attendus par le validateur. Le texte de l'identité manuelle remplace celui de la synthèse. `clothing_override` et `accessories_override`, s'ils sont non vides, remplacent exactement les champs correspondants. `pose_override` et `expression_override` remplacent les détails régionaux et sont aussi communiqués au VLM pour la cohérence globale (celle-ci n'est pas garantie). Des rôles visuels sont fournis au validateur pour résoudre les noms/lettres connus, sans déduire une position de l'ordre A–F. En l'absence de rôle fiable, le validateur conserve un terme générique et signale les corrections.
- `RPG Ollama Settings` : configuration partagée ; `num_predict` configurable au-delà de 2048 sans patch du plugin tiers, `num_ctx` 16384, `num_predict` 4096, seed VLM 42, température 0.1, top_p 0.9, deux nouvelles tentatives maximum (trois appels au total par étape en cas d'erreur), timeout 300 s par appel. `keep_alive=0`, `think=false`, pas de contexte de conversation réutilisé. Schéma JSON fourni dans `format`, validation stricte des clés et types, nouvelle tentative bornée en cas d'erreur ou de troncature. Pas de réparation silencieuse d'une réponse tronquée. Le rapport donne les tokens, `done_reason`, durée et tentatives ; une alerte de contexte est indicative, non une mesure exacte de VRAM.
- `RPG Ollama Generate` : nœud autonome facultatif pour des expériences avec un schéma plat (clés séparées par virgules, valeurs string), non nécessaire au workflow ; les analyseurs emploient directement le même client Python.
- `RPG Prompt Validator` : conserve les onze clés et l'isolation des triggers, résout autant que possible les références globales aux slots grâce aux rôles de la synthèse.
- `RPG Prompt Builder (Regional Debug)` : conserve les sorties positives/négatives du builder historique, ajoute les détails régionaux de pose et d'expression et une sortie texte avec les positifs effectivement transmis aux nœuds LoRA et le négatif partagé. Les `additional_negative` de chaque nœud LoRA sont encore ajoutés séparément lors de l'encodage.
- `RPG Optional ControlNet` : applique un modèle supplémentaire à la paire de conditionnements native. Trois exemplaires prêts pour Lineart, OpenPose/DWPose et Depth, tous désactivés et sans carte ni modèle pré-sélectionnés. Les activer seulement après connexion de la carte de contrôle appropriée et sélection du modèle SDXL compatible. Ce nœud ne fabrique pas lui-même les cartes ; utiliser les préprocesseurs déjà installés ou des cartes préparées. Toujours vérifier leurs aperçus et les proportions. Le Scribble existant reste indépendant.

## Premier test

Le workflow du dépôt est un modèle neutralisé, sans références privées. Renseigner les fichiers locaux (images, masques et modèles) et sélectionner les slots utiles. Pour un premier essai, un seul personnage actif en mode manuel permet de tester la synthèse texte. Les autres slots, le croquis et les ControlNets sont désactivés dans le modèle public. `Save Image` est en mode mute (2). Les nœuds Load Image peuvent devoir pointer vers un fichier valide même si leur branche est inactive, en raison de la validation de ComfyUI. Pour une scène à trois portraits actifs et un croquis, cinq appels hors retries sont attendus.

Inspecter :
- `Identity analysis — inspect physical traits` et `Identity report / cache` ; corriger les identités incertaines dans les profils.
- `Sketch analysis — inspect clothes, poses, faces` et `Sketch report` ; vérifier que le croquis est interprété indépendamment des portraits.
- `Synthesis details — identity vs attire` et `Synthesis report` ; vérifier les tenues, gestes et expressions par slot.
- `Validated JSON`, `Validation report`, `Global positive`, `Final regional positive prompts + shared negative`.

Après validation, réactiver Save Image (`Ctrl+M` sur le nœud) et garder les paramètres graphiques identiques pour comparer. Les ControlNets doivent rester désactivés lors du premier test. Ensuite, tester un seul supplémentaire à la fois, avec carte et modèle compatibles. La mémoire nécessaire augmente selon le nombre de ControlNets et de LoRA actifs. Ne pas considérer les valeurs de strength proposées comme optimales sans essai.

## Limites / état des tests

30 tests unitaires CPU (16 anciens + 14 nouveaux) : combinaisons 0–6, sélection paresseuse simulée, tailles distinctes, cache, appels isolés, schémas/retries, overrides, validation et routage des ControlNets avec appels natifs simulés. Graphe vérifié structurellement : ports, types, liens, DAG. Depuis cette validation initiale, la v0.4 a été exécutée sur ComfyUI/Ollama réel et sur GPU dans un cas à trois personnages. Les changements v0.5 ont depuis été testés sur un cas réel ; la v0.6 a depuis terminé sa campagne fonctionnelle V1–V6 ; suite CPU complète et couverture élargie en attente.

La séparation limite la fuite vestimentaire mais ne garantit ni la vérité des observations du VLM, ni la fidélité des LoRA, ni une anatomie parfaite. En mode automatic les faits restent une priorité d'instruction, pas une contrainte sémantique démontrable. Utiliser le mode manual pour une identité exacte. Les overrides locaux ne garantissent pas que le VLM adapte parfaitement les interactions globales. Le moteur graphique historique reste inchangé à l'exception de l'ajout optionnel des trois ControlNets. Le mode zéro personnage conserve le comportement historique du builder (paysage sans personnes). Aucun IP-Adapter, detailer ou upscale n'a été ajouté.

Lancer les tests depuis le dossier parent de l'extension :

```powershell
python -m unittest discover -s RPG_Illustration_Nodes/tests -v
```

Documentation de la version précédente : `README_v0.3.md` (historique, non applicable aux nouveaux nœuds).

Références techniques : https://docs.ollama.com/api/generate ; https://docs.ollama.com/capabilities/structured-outputs ; https://github.com/Comfy-Org/ComfyUI/blob/master/nodes.py .

### Nettoyage du workflow v2.5

Le groupe Multi-ControlNet réunit le preset, les quatre étages avec leurs toggles, les cartes et leurs aperçus. Pour une copie personnelle déjà migrée : `py -3 .\\scripts\\cleanup_controlnet_v6.py "CHEMIN_WORKFLOW_PERSONNEL.json"`. Une nouvelle copie `- cleaned.json` est créée sans écraser l'original. Les anciens nœuds Apply/Loader sont retirés uniquement s'ils n'ont plus de consommateur ; l'inversion reste si elle alimente une carte manuelle. Le booléen Scribble historique, s'il est autonome et exclusivement connecté à Scribble, est reporté dans son widget intégré. Les autres paramètres et connexions sont conservés. Le nettoyage ne change pas la force Scribble : en Custom, régler le nouveau nœud sur 1.00 pour reproduire M5. Le script de migration appelle aussi ce nettoyage. Validation structurelle du modèle public effectuée ; nettoyage personnel vérifié dans les rapports réels. Tests automatisés du script à exécuter.

### Hand Detailer — première étape expérimentale (2026-12-14)

Nouveau nœud **RPG Regional Hand Detector (Manual Preview)** : sélection manuelle de boîtes en coordonnées du rendu, association par recouvrement des masques A–F, aperçu annoté et rapport JSON. Plusieurs mains peuvent appartenir au même slot ; les boîtes qui se chevauchent et les associations ambiguës restent non assignées. Pas de détection anatomique automatique, de segmentation de doigts, de sampling ou de nouvelle dépendance. Le nœud est désactivé par défaut ; le workflow canonique et les versions restent inchangés.

Ajout manuel dans ComfyUI : connecter image issue du VAE Decode (sans retouches), scene depuis RPG Scene Inputs (Split), et les mêmes masks A–F que le Face Detector. Relier preview à Preview Image et report à un visualiseur STRING. boxes_json accepte une liste de 0 à 12 boîtes [x1,y1,x2,y2] en pixels du rendu, origine en haut à gauche, bornes finales exclusives. Exemple de syntaxe uniquement : [[10,20,50,80]]. Seuils .50/.15, solo_use_mask=False. Vert = associé, orange = non assigné ; une boîte ne prouve pas qu'une main est présente. Les masques de ratio différent sont étirés comme pour les visages et signalés.

Essais H1 : désactivé (disabled, regions=[]), puis H2 : deux boîtes non chevauchantes autour de mains visibles sur le nouveau rendu générique, vérifier attribution et aperçu ; H3 : ajouter une boîte ambiguë ou chevauchant une autre, vérifier rejet conservateur. Ne pas inventer les doigts occultés. Transmettre rendu, aperçu et rapport. Suite CPU : 5 nouveaux tests ciblés ajoutés, non exécutés ; exécuter avec le Python virtuel ComfyUI. Prochaine étape après validation : source automatique de candidats (DWPose/keypoints à vérifier), puis masques et retouche. Aucune campagne antérieure à répéter.

### 2026-12-14 — Migration personnelle du Hand Detector

- L'utilisateur rappelle que les nouvelles fonctions doivent être ajoutées à son workflow personnel par script de migration, en conservant ses réglages et ses données de personnages. Utiliser systématiquement cette approche pour les prochaines branches, sans demander ni publier le JSON personnel.
- `scripts/add_hand_preview_v7.py` ajoute trois nœuds (Hand Detector désactivé, aperçu et rapport mutés) et un groupe directement au fichier personnel existant, par remplacement atomique après validation. Aucun fichier de workflow supplémentaire ni sauvegarde permanente générés. Réutilise les connexions image/scene/masques du Face Detector existant, vérifie les liens et l'absence de cycle. Les seuls changements aux nœuds existants concernent les listes de liens sortants nécessaires. Le rapport reste séparé du Debug Markdown. Script non exécuté dans cette session ; sources vérifiées sur le graphe canonique. Prochaine action : migration locale puis H1–H3. Aucun changement de code de rendu ni des réglages personnels.

### 2026-12-14 — Politique de migration personnelle en place

- Instruction explicite utilisateur : conserver un seul fichier de workflow personnel ; les scripts de migration à venir doivent mettre à jour le fichier fourni en place, pas créer de nouvelles copies suffixées. Cette consigne remplace la politique précédente de création de copies. Préserver les données, réglages et connexions existants ; valider avant écriture, utiliser un fichier temporaire dans le même dossier puis remplacement atomique, ne rien modifier si la migration échoue ou est déjà appliquée. Fermer ComfyUI avant migration. Pas de sauvegarde permanente automatique pour cette migration ; aucun fichier personnel transmis au dépôt.
- `scripts/add_hand_preview_v7.py` mis à jour en conséquence. La commande et le nom du script restent identiques. Une seule occurrence existante du Hand Detector entraîne une sortie sans modification ; les doublons sont refusés. Script non exécuté localement à ce stade. Les anciens scripts historiques ne sont pas modifiés rétroactivement.

### 2026-12-14 — Hand Detector automatique (prototype)

- Ajout du mode automatic au même identifiant de nœud, manuel conservé par défaut et aucune retouche. Appel différé DWPreprocessor existant, modèles yolo_nas_m_fp16.onnx et dw-ll_ucoco_384.onnx déjà utilisés dans le workflow. Contrat IMAGE/POSE_KEYPOINT vérifié dans le code public amont, pas dans la version locale installée. Points exportés valides/invalides (pas confiance calibrée), minimum 8 sur 21, marge boîte 10 %, pas de complétion des doigts. Padding explicite bas/droite multiple de 64, coordonnées pixels conservées ; schéma/canvas inattendu refusé. Attribution et rejet des chevauchements inchangés. Plus de 12 candidats refusés. L'extension tierce peut télécharger ses modèles s'ils manquent ; réutiliser les modèles déjà présents.
- Migration en place scripts/enable_hand_auto_v7.py : cinq widgets ajoutés à la branche existante, valeurs précédentes et liens préservés, remplacement atomique, pas de copie permanente. Mode manuel conservé. Workflow canonique non modifié pour cette étape. Quatre nouveaux tests CPU ciblés ajoutés, 79 attendus ; non exécutés après modification.
- Protocole HA1 : même rendu que H1–H3, enabled=True, mode=automatic, min_points=8, box_padding=.10, min_overlap=.50, min_margin=.15, solo_use_mask=False ; vérifier aperçu et JSON, compter candidats, attributions, points et rejets ; aucune attente imposée de trois mains détectées. HA2 : mode=manual, mêmes boîtes H2, vérifier résultat B/C identique, sans changer les autres paramètres. Ne pas répéter H1–H3 ni ajouter de campagne. Puis suite CPU 79 prévue avant builder. Aucun résultat réel acquis pour le mode automatique. Rapport séparé de Debug Markdown. Aucune donnée privée publiée.

### 2026-12-14 — Correctif de déduplication automatique des mains

- Conserver les indices articulaires OpenPose originaux (0–20) lors du filtrage des points. Comparer les candidats de même côté provenant de personnes DWPose distinctes : IoU >= .75, >=12 points homologues, distance moyenne normalisée <= .06, maximale <= .15, poignet commun et distance <= .08. Normalisation par le plus petit grand côté des deux boîtes. Seuils expérimentaux conservateurs, non calibrés. Ne dédupliquer que les groupes dont chaque paire satisfait les critères ; les chaînes ambiguës restent soumises au rejet des chevauchements. Choix du représentant par nombre de points disponibles puis ID croissant, pas par confiance anatomique. Pas de fusion des boîtes/points ni reconstruction des doigts. IDs conservés, éventuellement non consécutifs.
- Déduplication automatique uniquement, avant association et protection existante. Rapport raw_candidate_count, duplicates (IDs et métriques), deduplication (seuils), joint_indices. Pas de nouveau widget, port, dépendance ou migration de workflow ; mode manuel inchangé. Quatre nouveaux tests CPU ciblés ajoutés, total 83 attendu, non exécutés après correctif.
- Protocole HA1 bis : même rendu et paramètres HA1, mode automatic, enabled True, min_points 8, box_padding .10, min_overlap .50, min_margin .15. Vérifier rapport et aperçu : doublons probables de la main isolée supprimés si critères satisfaits, attribution B récupérée si aucun conflit restant ; conserver rejets des mains centrales ambiguës. Ne pas imposer de nombre de doublons ou de mains détectées avant mesure. Puis suite CPU 83 prévue ; pas de répétition HA2 ni H1–H3. Aucun résultat réel post-correctif acquis, aucune donnée privée publiée.
