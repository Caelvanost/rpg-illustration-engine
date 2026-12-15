# Changelog

## Consolidation Alpha 2 — 15 décembre 2026

**Engine v2.6 alpha 2 / Nodes v0.7 alpha 2 — base fonctionnelle expérimentale.** Les campagnes visage F/FM/FD, mains H/HA/HM/HD, prompts HP et intégration FH sont clôturées sur le cas de référence ; dernière suite CPU utilisateur : 96 tests, OK, 0.300 s avant consolidation du workflow canonique.

Le workflow canonique comprend désormais 141 nœuds et 301 liens : chaîne visage puis mains, second détecteur facial sur la sortie visage, six encodeurs anatomiques, aperçu et sauvegarde finaux facultatifs. Audit structurel effectué : IDs uniques, liens réciproques et types concordants, aucun cycle. Le workflow canonique consolidé n'a pas été chargé/exécuté dans ComfyUI. Les réglages de génération existants sont conservés ; nouveaux Detailers et approbations OFF, protection faciale ON, sorties supplémentaires mutées. Le détecteur mains est désactivé avec mode automatique présélectionné ; YuNet reste à sélectionner localement sur les deux détecteurs, aucun modèle fourni. Les valeurs de référence restent guards 5/10, feather 16, couverture .25, filtre ON, joint_radius .08, min_points 8, box_padding .10, steps16 cfg5 denoise .45 target512 padding .35 ; prompts anatomiques facultatifs OFF. Aucun changement de défaut dans le code Python des nœuds. Les valeurs LoRA non câblées des encodeurs anatomiques sont à synchroniser avec leurs encodeurs d'origine.

Migration unique pour workflow personnel Alpha 2 possédant déjà la branche visage : fermer ComfyUI, mettre à jour le dépôt, exécuter `py -3 .\scripts\consolidate_alpha2_v7.py "CHEMIN_WORKFLOW_PERSONNEL.json"` puis synchroniser les custom nodes avec le script local habituel. Le script compose les migrations historiques en mémoire, écrit une seule fois atomiquement, sans copie permanente ; un graphe déjà intégré reconnu est conservé. Les approbations de mains sont remises à vide et leur Detailer OFF seulement lors de l'intégration initiale. Un workflow plus ancien sans branche visage nécessite sa migration historique ; configurations partielles ou personnalisées incompatibles peuvent être refusées. Script consolidé non exécuté dans un environnement Python lors de cette consolidation. Ne pas remplacer un workflow personnel par le canonique.

Limites : faux positifs YuNet, attribution des mains superposées, ratios des masques, efficacité anatomique modeste, identité exacte hors masque et VRAM combinée non mesurées, couverture réelle de zéro à six personnages non démontrée. Les 96 tests ne couvrent pas spécifiquement le graphe ni l'encodage anatomique. Aucune campagne supplémentaire demandée, aucun test CPU ajouté, aucune donnée privée publiée. Prochain chantier proposé : inpainting régional comme socle du Character Replacement, puis IP-Adapter régional et consolidation du mode texte. Ne pas assimiler cette consolidation à une version finale.

## Développement en cours — Hand Detailer
- Prototype manuel de régions de mains, association A–F et aperçu, opt-in. Cinq tests CPU ajoutés non exécutés. Aucun sampling ni changement de workflow.

## v0.7 alpha 2 — consolidation (2026-12-14)
- Validation fonctionnelle du 14 décembre 2026 : F1–F8, FM1–FM5 et FD1–FD6 exécutés sur un cas à trois personnages ; 70 tests CPU réussis avant cette consolidation. FM5 retire 418 pixels isolés sans changer A/B ; FD5 : 17,805 s pour trois retouches, pic GPU global échantillonné 7 152 / 16 376 Mio (base potentiellement en cache). FD6 : disabled_or_no_approval, aucune retouche, égalité visuelle seulement. Réglages initiaux révisés : guards 5/10, feather 16, couverture .25, filtre ON, denoise .45, steps 16, CFG 5, taille 512, padding .35. Correction plus visible à .45 mais qualité non garantie. Détecteur, builder, detailer et approbations restent OFF par défaut. Limites : alignement, microdétails, hooks LoRA non isolés, égalité exacte hors masque non mesurée en réel, couverture 0–6 et pipeline à froid non validés. Version alpha 2 conservée.
- Défauts Python, workflow canonique et migration alpha 1 harmonisés ; aucun changement d'algorithme ni de ports. Les copies personnelles existantes ne sont pas modifiées. Suite CPU non relancée après consolidation.

## v0.7 alpha 2 — retouches faciales expérimentales
- Correctif FM5 : plus grande composante 8-connexe facultative (ON par défaut), avant feather et contrôle de couverture ; diagnostics des fragments supprimés, migration en place et tests synthétiques ajoutés. Validation réelle à faire.
- F1–F8 fonctionnellement vérifiés sur un cas, alignement des masques approximatif ; max_side proposé à 2048.
- Construction/aperçu des masques protégés, approbations par slot, retouche séquentielle native et sortie indépendante, tous facultatifs.
- Empreintes locales de cohérence image/masques, diagnostics Markdown opt-in, migration non destructive.
- Tests CPU ajoutés non exécutés ; graphe vérifié structurellement. Vérifier overlays avant retouche, sampler GPU et VRAM non validés.

## v0.7 alpha 1 — correctif du sélecteur de modèle
- `model_name` devient un COMBO natif listant les fichiers ONNX locaux du dossier face_detection, avec option `(None)` et message explicite si aucun modèle sélectionné à l'activation.
- Workflow public et migration mis à jour ; tests ciblés ajoutés, non exécutés. Aucun changement de détection ni de rendu.

## v0.7 alpha 1 — détection de visages régionale
- Nouveau nœud CPU opt-in YuNet, association spatiale aux masques, aperçu annoté et rapport JSON ; aucune retouche.
- Branche d'aperçu indépendante, migration personnelle non destructive, aperçu et rapport mutés par défaut.
- Tests CPU ajoutés mais non exécutés ; graphe public vérifié, détection et import réels à tester. Suite v0.6 encore ouverte.

## v0.6 beta — clôture fonctionnelle v2.5 (2026-12-13)
- Campagne V1–V6 terminée : Lineart manuel, Custom/Disabled, Debug OFF, Lazy Execution sur Scribble Only et mesure GPU à froid ; nettoyage personnel vérifié.
- Presets Scribble + Lineart et Depth + Lineart reproduits visuellement ; cartes DWPose globales et régionales produites. Aucun gain anatomique général revendiqué.
- Référence mémoire sur un seul cas à trois personnages : 14 979 / 16 376 Mio, 188,38 s au total à froid, aucun OOM constaté. Logs non exhaustifs et échantillonnage GPU global à ~1 Hz.
- Suite CPU complète et validation élargie encore ouvertes. Prochaine priorité : retouches locales régionales séquentielles v0.7 / v2.6 ; Pose Refinement différé.
- Documentation uniquement, aucun changement des algorithmes ni du workflow, version bêta conservée.

## v0.6 beta — workflow cleanup
- Regroupe preset, étages/toggles intégrés, cartes et aperçus. Nettoyage non destructif des copies personnelles migrées ; conservation des sources de cartes encore connectées.
- Aucun changement des nœuds Python de rendu. Vérification du graphe public ; nettoyage personnel vérifié en conditions réelles, tests automatisés à exécuter.

## v0.6 beta
- Préprocesseurs automatiques/manuels optionnels ; OpenPose régional expérimental par masques A–F, fusion screen.
- Presets Multi-ControlNet avec valeurs effectives et mode Custom rétrocompatible.
- Workflow v2.5 : 114 nœuds, 181 liens, 15 groupes ; aperçu par carte, tous désactivés/mutés par défaut.
- Export des réglages graphiques soumis dans le Markdown ; console pour les applications ControlNet réussies.
- Tests CPU ajoutés, non exécutés dans cette session ; vérification structurelle du graphe (liens et DAG). Validation réelle initialement à faire, campagne fonctionnelle depuis clôturée ci-dessus.

## v0.5.1 beta
- Nœud RPG Debug Markdown : export local facultatif des neuf diagnostics, UTF-8, fichiers uniques, aucune requête supplémentaire.
- Workflow v2.4.1 : 108 nœuds, 165 liens, 14 groupes ; export désactivé par défaut, paramètres existants inchangés.
- Script de migration non destructif pour workflows personnels v2.3/v2.4.
- Six nouveaux tests CPU réussis ; anciens tests non relancés ; nouveau nœud à valider dans ComfyUI.

## v0.5 beta
- Conservation canonique facultative stricte, rapport de l'identité réellement sélectionnée et comparaison lexicale avec la synthèse.
- Rôles spatiaux régionaux facultatifs ; valeurs de compatibilité pour les anciens workflows.
- Filtrage des marqueurs d'absence isolés et des accessoires supposés dans le champ d'identité dédié.
- Analyse des occultations, contacts et incertitudes du croquis ; diagnostics et consignes de synthèse.
- Workflow v2.4 : deux réglages facultatifs activés, graphe et moteur graphique inchangés.
- 34 tests CPU réussis ; validation structurelle du graphe ; intégration réelle v0.5 à vérifier.

## v0.4 beta
- Analyse indépendante des portraits (cache RAM et profils manuels), du croquis (résolution distincte), puis synthèse texte.
- Quatre champs de surcharge par personnage et diagnostics des étapes et prompts régionaux.
- Client Ollama local avec schéma JSON, validation stricte, retries bornés, statistiques et budget de sortie configurable.
- Rôles visuels pour réduire les identifiants internes dans les champs globaux.
- Trois ControlNets supplémentaires facultatifs et désactivés par défaut.
- Six anciens types de nœuds conservés ; 9 nouveaux types.
- Workflow v2.3 dérivé du fichier v2.2 transmis ; 107 nœuds, 156 liens, 14 groupes. Save Image désactivé pour validation VLM.
- 30 tests CPU réussis et contrôles structurels du graphe ; intégration réelle non testée.

## v0.3 beta
- Six champs facultatifs `character_name_a` ... `character_name_f` dans RPG Scene Inputs.
- Mapping image/nom et métadonnées `scene.names`, anciens ports conservés.
- Normalisation des diacritiques hors triggers, filtrage lexical des identifiants dans les phrases et tags, réinjection exacte des triggers, diagnostic des conflits.
- Remplacement des identifiants globaux par des rôles de secours sans inventer de position ; signalement des corrections.
- RPG Prompt Builder revérifie les données et le négatif global de base.
- Workflow v2.2 issu du fichier utilisateur v2.1 : noms A-C préremplis, LoRA et chemins des masques conservés, System Prompt simplifié. Save Image reste désactivé.
- 16 tests CPU, dont 5 nouveaux tests ; appels natifs simulés. Pas de test dans ComfyUI ni de rendu GPU.

# Changelog

## v0.2 beta

- Scene Inputs : images facultatives, descriptions manuelles optionnelles, sortie `scene` ajoutée après les quatre sorties existantes.
- Prompt Validator : JSON normalisé, triggers autonomes exacts, rapport de corrections.
- Prompt Builder : agrégation des prompts et du négatif artistique, sans nœuds Join Strings supplémentaires.
- Character Conditioning : LoRA facultatif, hooks natifs et encodage CLIP positif/négatif.
- Regional Conditioning : sélection paresseuse des slots actifs, mode zéro et mode solo, combinaison masquée native.
- ControlNet Switch : sélection paresseuse des paires avant le sampler.
- 11 tests unitaires CPU (y compris les combinaisons d'activation). Tests d'intégration ComfyUI/GPU non réalisés.

### 2026-12-14 — Hand Detector automatique (prototype)

- Ajout du mode automatic au même identifiant de nœud, manuel conservé par défaut et aucune retouche. Appel différé DWPreprocessor existant, modèles yolo_nas_m_fp16.onnx et dw-ll_ucoco_384.onnx déjà utilisés dans le workflow. Contrat IMAGE/POSE_KEYPOINT vérifié dans le code public amont, pas dans la version locale installée. Points exportés valides/invalides (pas confiance calibrée), minimum 8 sur 21, marge boîte 10 %, pas de complétion des doigts. Padding explicite bas/droite multiple de 64, coordonnées pixels conservées ; schéma/canvas inattendu refusé. Attribution et rejet des chevauchements inchangés. Plus de 12 candidats refusés. L'extension tierce peut télécharger ses modèles s'ils manquent ; réutiliser les modèles déjà présents.
- Migration en place scripts/enable_hand_auto_v7.py : cinq widgets ajoutés à la branche existante, valeurs précédentes et liens préservés, remplacement atomique, pas de copie permanente. Mode manuel conservé. Workflow canonique non modifié pour cette étape. Quatre nouveaux tests CPU ciblés ajoutés, 79 attendus ; non exécutés après modification.
- Protocole HA1 : même rendu que H1–H3, enabled=True, mode=automatic, min_points=8, box_padding=.10, min_overlap=.50, min_margin=.15, solo_use_mask=False ; vérifier aperçu et JSON, compter candidats, attributions, points et rejets ; aucune attente imposée de trois mains détectées. HA2 : mode=manual, mêmes boîtes H2, vérifier résultat B/C identique, sans changer les autres paramètres. Ne pas répéter H1–H3 ni ajouter de campagne. Puis suite CPU 79 prévue avant builder. Aucun résultat réel acquis pour le mode automatique. Rapport séparé de Debug Markdown. Aucune donnée privée publiée.

### 2026-12-14 — Correctif de déduplication automatique des mains

- Conserver les indices articulaires OpenPose originaux (0–20) lors du filtrage des points. Comparer les candidats de même côté provenant de personnes DWPose distinctes : IoU >= .75, >=12 points homologues, distance moyenne normalisée <= .06, maximale <= .15, poignet commun et distance <= .08. Normalisation par le plus petit grand côté des deux boîtes. Seuils expérimentaux conservateurs, non calibrés. Ne dédupliquer que les groupes dont chaque paire satisfait les critères ; les chaînes ambiguës restent soumises au rejet des chevauchements. Choix du représentant par nombre de points disponibles puis ID croissant, pas par confiance anatomique. Pas de fusion des boîtes/points ni reconstruction des doigts. IDs conservés, éventuellement non consécutifs.
- Déduplication automatique uniquement, avant association et protection existante. Rapport raw_candidate_count, duplicates (IDs et métriques), deduplication (seuils), joint_indices. Pas de nouveau widget, port, dépendance ou migration de workflow ; mode manuel inchangé. Quatre nouveaux tests CPU ciblés ajoutés, total 83 attendu, non exécutés après correctif.
- Protocole HA1 bis : même rendu et paramètres HA1, mode automatic, enabled True, min_points 8, box_padding .10, min_overlap .50, min_margin .15. Vérifier rapport et aperçu : doublons probables de la main isolée supprimés si critères satisfaits, attribution B récupérée si aucun conflit restant ; conserver rejets des mains centrales ambiguës. Ne pas imposer de nombre de doublons ou de mains détectées avant mesure. Puis suite CPU 83 prévue ; pas de répétition HA2 ni H1–H3. Aucun résultat réel post-correctif acquis, aucune donnée privée publiée.

### 2026-12-14 — Regional Hand Mask Builder (prototype)
- Ajout hand_masks.py, nœud RPGRegionalHandMaskBuilder, plan indexé par ID de main (plusieurs mains par slot). Support automatique : disques autour des points DWPose disponibles, segments entre articulations adjacentes présentes, enveloppe convexe de la paume si points nécessaires disponibles ; support manuel : boîte entière. Aucun doigt manquant reconstruit, aucune segmentation anatomique. Intersection avec masque propre >=.70 érodé, exclusion des autres slots >=.10, autres boîtes mains et toutes boîtes visages dilatées ; filtre plus grande composante puis feather intérieur. Couverture calculée relativement au support, box_coverage séparée. Alpha indépendant et sans chevauchement. Protection limitée aux objets détectés ; exige un visage attribué pour chaque slot actif et même image/masques que les deux détecteurs, sinon refus. Hand Detector enrichi des empreintes internes sans modifier son rapport JSON. Aucun sampling.
- Défauts expérimentaux : enabled=False, edge_guard=5, neighbor_guard=10, feather=16, min_coverage=.25, joint_radius=.08 (fraction du grand côté de la boîte), filter_components=True. Migration scripts/add_hand_masks_v7.py en place : branche de trois nœuds, builder désactivé, sorties mutées, réutilisation des sources existantes ; fichier canonique inchangé. Six tests CPU ciblés ajoutés, total 89 attendu, pas encore exécutés.
- Campagne HM1 : builder OFF, sorties preview/report démutées, attendu disabled et aperçu noir 64×64. HM2 : builder ON, Hand Detector automatique réglages HA1 bis, Face Detector ON mêmes sources, Face Mask Builder et Face Detailer OFF ; attendu une seule main B potentiellement éditable (si couverture suffisante), trois régions centrales unassigned, face_overlap_pixels=0 et ambiguous_overlap_pixels=0 pour région calculée, vérifier visuellement enveloppe et doigts. Transmettre aperçu et rapport JSON du builder. HM3 : mode manuel Hand Detector, reprendre les trois boîtes H3 déjà validées, builder ON mêmes paramètres ; vérifier main B seule, deux régions ambiguës exclues et compteurs de protection nuls ; comparer qualitativement support manuel et automatique, pas d'égalité exigée. Puis suite CPU 89. Aucun test intermédiaire, ni modification des seuils antérieurs, ni données privées publiées. Code et migration non exécutés en environnement réel ; choix des paramètres par agent, à valider.

### 2026-12-14 — Regional Hand Detailer (prototype de sampling)
- Ajout hand_detail.py et enregistrement RPGRegionalHandDetailer. Approbation explicite par liste JSON d'IDs du plan courant, tri croissant, maximum 12 ; défaut OFF et []. Désactivation, absence d'approbation ou denoise nul : passthrough sans sampling. ID absent : aucun sampling, rapport no_eligible_regions. Contrôle du digest image, statut plan, bornes, alpha fini dans [0,1], support non vide contenu dans boîte et absence de chevauchement. Les IDs peuvent changer entre détections : relire le rapport de masque avant chaque approbation ; pas de verrouillage cryptographique de l'approbation au plan.
- Réutilisation de crop_bounds/sample_patch/composite du Face Detailer, crops depuis image originale, sampling séquentiel, seed base+ID-1, composition strictement limitée à alpha. Modèle/VAE et conditionnements bruts par slot repris de la branche visage, hooks LoRA non isolés expérimentalement. Pas encore de prompts anatomiques dédiés ni de chaîne combinée visage+mains : première version indépendante sur rendu original. Aucun changement de Face Detailer ou des seuils de masque. Défauts expérimentaux steps16 cfg5 denoise .45 target512 padding .35, dpmpp_2m/karras.
- Migration en place scripts/add_hand_detail_v7.py : nœud detailer OFF, aperçu/rapport/save mutés, sources existantes préservées, aucune copie permanente, workflow canonique inchangé. Sept tests CPU ciblés ajoutés, total 96 attendu ; code, migration et tests non exécutés en environnement réel.
- Protocole HD1 : même rendu, Face Detector ON, Face Mask Builder/Detailer OFF, Hand Detector automatic et Hand Mask Builder ON réglages HM2, lire plan courant ; detailer OFF, approved_hands=[], sorties démutées, attendu disabled_or_no_approval, image inchangée. HD2 : detailer ON, approuver seulement ID courant de la main B avec status review_required (ID 2 en HM2 mais non garanti), défauts ci-dessus ; attendre une retouche sampled et comparer visuellement, transmettre image et JSON. HD3 : même ID/seed, comparer denoise .25 et .45 (réutiliser HD2 pour .45), sans autres changements ; choisir selon qualité. HD4 : enabled True, approved_hands=[] ; aucune retouche. Puis suite CPU 96. Pas de test multi-main réel sur cette scène puisque régions centrales ambiguës ; pas de campagne supplémentaire intercalée. Aucune donnée privée publiée.

### 2026-12-15 — Résolution YuNet via chemins ComfyUI
- Après mise à jour ComfyUI annoncée 0.49, console utilisateur confirme poids ONNX présent (232589 octets) dans un répertoire externe distinct du models_dir retourné par Python hors serveur. Cause exacte du changement de configuration non démontrée. face_regions.py utilise désormais catégorie face_detection de folder_paths, enregistre le répertoire natif sans écraser les chemins configurés, énumère et résout les fichiers ONNX directs dans le même ordre de priorité, conserve contrôle de basename et confinement par répertoire. Pas de téléchargement, chemin privé codé en dur, déplacement de modèle ni migration workflow. La catégorie face_detection doit être déclarée dans la configuration extra_model_paths réellement chargée par le serveur si le modèle est externe. Test existant de liste déroulante enrichi, total CPU toujours 96 ; non exécuté après correctif. Vérifier réapparition du modèle après synchronisation et redémarrage, reprendre HP1/HP2 prévus sans campagne intermédiaire. Aucun changement de seuil facial.
- Rattrapage documentation HP : encodeurs anatomiques séparés A–F, prompts positifs/négatifs ajoutés aux textes individuels, mêmes hooks LoRA à l'encodage ; valeurs widgets LoRA copiées à la migration et à maintenir synchronisées manuellement si non câblées. use_anatomy=False par défaut, choix lazy, diagnostic conditioning_mode. Migration add_hand_anatomy_v7.py en place. HP1 .45 et HP2 .25, même main approuvée après revue du plan, comparer HD2/HD3-A sans relancer les références. Code et migration HP non validés en environnement réel ; aucun nouveau test CPU ajouté à cette étape. Aucune donnée privée publiée.

### 2026-12-15 — Intégration Face + Hand Detailer par migration du graphe
- scripts/integrate_detailers_v7.py chaîne la sortie Face Detailer vers Hand Detector, Hand Mask Builder et Hand Detailer. Ajoute un second Face Detector dédié à la protection sur l'image après retouche faciale, copie ses paramètres et sources scène/masques, enabled=True ; détecteur facial initial inchangé. Les contrôles de digest existants restent actifs. Aucun nouveau nœud Python, aucune modification du sampling. Bypass indépendants via enabled=False, pas via bypass graphique. La sortie Hand Detailer devient sortie finale ; aperçus et sauvegardes existants conservés, titres finaux actualisés. Le rendu principal et les sorties intermédiaires restent disponibles. Migration atomique en place, contrôle des liens et cycles, refus des structures inattendues, réexécution sans modification sur graphe intégré reconnu. Réinitialise enabled=False et approved_hands=[] uniquement pour Hand Detailer afin de ne pas réutiliser les anciens IDs. Réglages des deux détecteurs faciaux copiés, à maintenir cohérents si modifiés ensuite. Workflow canonique inchangé.
- Protocole FH1 : deux Detailers OFF, vérifier sortie finale et rapports sans retouches. FH2 : Face Detailer ON, approbation d'un slot facial éligible après revue du plan (A ou B selon rapport), Hand Detailer OFF ; activer aperçu/rapport du Hand Mask Builder, vérifier nouveau plan sur image corrigée et protections, relever ID main B si éligible. FH3 : mêmes réglages faciaux, Hand Detailer ON avec seul ID courant revu, vérifier deux rapports completed et sortie finale, aucune région ambiguë approuvée ; si plan change, ne pas réutiliser ID aveuglément. FH4 : Face Detailer OFF, vider approbation main, revoir plan sur image de base puis approuver ID courant éligible ; vérifier visage sans retouche et main seule. Puis suite CPU existante 96 (aucun nouveau test ajouté à cette étape). Pas de répétition des campagnes antérieures. Code migration non exécuté sur workflow personnel ; pas de garantie de VRAM ni de qualité graphique, pas de verrouillage cryptographique des approbations aux IDs. Aucune donnée privée publiée.
