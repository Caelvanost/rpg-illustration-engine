# Roadmap — RPG Illustration Engine

## Consolidation Alpha 2 — 15 décembre 2026

**Engine v2.6 alpha 2 / Nodes v0.7 alpha 2 — base fonctionnelle expérimentale.** Les campagnes visage F/FM/FD, mains H/HA/HM/HD, prompts HP et intégration FH sont clôturées sur le cas de référence ; dernière suite CPU utilisateur : 96 tests, OK, 0.300 s avant consolidation du workflow canonique.

Le workflow canonique comprend désormais 141 nœuds et 301 liens : chaîne visage puis mains, second détecteur facial sur la sortie visage, six encodeurs anatomiques, aperçu et sauvegarde finaux facultatifs. Audit structurel effectué : IDs uniques, liens réciproques et types concordants, aucun cycle. Le workflow canonique consolidé n'a pas été chargé/exécuté dans ComfyUI. Les réglages de génération existants sont conservés ; nouveaux Detailers et approbations OFF, protection faciale ON, sorties supplémentaires mutées. Le détecteur mains est désactivé avec mode automatique présélectionné ; YuNet reste à sélectionner localement sur les deux détecteurs, aucun modèle fourni. Les valeurs de référence restent guards 5/10, feather 16, couverture .25, filtre ON, joint_radius .08, min_points 8, box_padding .10, steps16 cfg5 denoise .45 target512 padding .35 ; prompts anatomiques facultatifs OFF. Aucun changement de défaut dans le code Python des nœuds. Les valeurs LoRA non câblées des encodeurs anatomiques sont à synchroniser avec leurs encodeurs d'origine.

Migration unique pour workflow personnel Alpha 2 possédant déjà la branche visage : fermer ComfyUI, mettre à jour le dépôt, exécuter `py -3 .\scripts\consolidate_alpha2_v7.py "CHEMIN_WORKFLOW_PERSONNEL.json"` puis synchroniser les custom nodes avec le script local habituel. Le script compose les migrations historiques en mémoire, écrit une seule fois atomiquement, sans copie permanente ; un graphe déjà intégré reconnu est conservé. Les approbations de mains sont remises à vide et leur Detailer OFF seulement lors de l'intégration initiale. Un workflow plus ancien sans branche visage nécessite sa migration historique ; configurations partielles ou personnalisées incompatibles peuvent être refusées. Script consolidé non exécuté dans un environnement Python lors de cette consolidation. Ne pas remplacer un workflow personnel par le canonique.

Limites : faux positifs YuNet, attribution des mains superposées, ratios des masques, efficacité anatomique modeste, identité exacte hors masque et VRAM combinée non mesurées, couverture réelle de zéro à six personnages non démontrée. Les 96 tests ne couvrent pas spécifiquement le graphe ni l'encodage anatomique. Aucune campagne supplémentaire demandée, aucun test CPU ajouté, aucune donnée privée publiée. Prochain chantier proposé : inpainting régional comme socle du Character Replacement, puis IP-Adapter régional et consolidation du mode texte. Ne pas assimiler cette consolidation à une version finale.

Dernière mise à jour : 15 décembre 2026.

Ce document centralise les améliorations à développer. Les priorités et les versions cibles sont indicatives ; les cases ne sont cochées qu'après validation effective. Voir [AGENTS.md](AGENTS.md) pour les invariants techniques et les règles de contribution.

## Vision produit — trois modes complémentaires

Objectifs explicites de l'utilisateur (14 décembre 2026) :
- **Sketch to Image** : finir un croquis en y intégrant les personnages désignés.
- **Character Replacement** : remplacer les personnages sélectionnés d'une image existante par les personnages désignés.
- **Text to Image** : générer une illustration à partir d'une description en langage naturel avec les personnages désignés.

Proposition d'architecture (non encore implémentée) : un socle partagé de profils d'identité, LoRA et conditionnements régionaux A–F, analyse/synthèse textuelle, contrôles graphiques facultatifs, rendu et retouches locales. Trois routes d'entrée distinctes, sans dupliquer les modules. Sketch : composition issue du trait, masques et ControlNet adaptés. Replacement : analyse de l'image source, sélection/association explicite des sujets, masques de remplacement, img2img/inpainting régional et composite préservant les zones non sélectionnées ; pose, tenue, style et décor conservés ou modifiés selon consignes explicites. Text : description vers plan de scène, rôles spatiaux et prompts ; placement/masques manuels ou assistés à développer, aucun croquis obligatoire. Ne pas confondre remplacement intégral de personnage et retouche faciale.

Le mode croquis est déjà partiellement validé ; le pipeline sans croquis possède des briques mais la génération libre avec placement fiable et le remplacement intégral ne sont pas validés. Prochain chantier Hand Detailer maintenu comme brique commune ; ensuite proposition de remplacement régional puis consolidation du mode texte, avec IP-Adapter régional en appui éventuel. Ordre et versions indicatifs, aucun nouveau test ajouté à la campagne actuelle. Confidentialité locale et approbations explicites conservées.

## Baseline validée partiellement — Nodes v0.4 bêta / Engine v2.3 bêta

- [x] Séparation des analyses de portraits, de croquis et de la synthèse textuelle.
- [x] Profils permanents automatiques/manuels et surcharges de scène.
- [x] Client Ollama local avec schémas JSON, retries bornés et diagnostics.
- [x] Premier test réel de la chaîne VLM avec trois personnages : cinq appels réussis dès la première tentative, aucune troncature constatée, onze champs finaux et triggers correctement isolés.
- [x] Réduction constatée de la contamination des tenues par les portraits dans les prompts.
- [x] Premier rendu graphique réel à trois personnages comparé au croquis : identités, tenues, composition et direction artistique globalement fidèles. Défauts résiduels des mains, occultations et textures de membres ; validation limitée à ce cas.
- [ ] Vérifier les hits du cache d'identité sur une deuxième exécution et après modification de la scène.
- [ ] Étendre la validation réelle aux configurations de zéro à six personnages, avec/sans croquis et références.

## v0.5 / Engine v2.4 — Fiabilité des prompts et préservation de l'identité

Implémentation initiale livrée : mode strict facultatif, filtrage d'absence, rôles spatiaux facultatifs, champs de visibilité/contacts/incertitude, filtrage du champ d'accessoires d'identité, diagnostics. 34 tests CPU avec mocks réussis ; 107 nœuds et 156 liens conservés. Les critères visuels et la validation réelle de la v0.5 restent ouverts.

- [x] Implémenter et tester sur CPU les deux nouveaux réglages de synthèse.
- [x] Conserver les onze champs, les identifiants de nœuds et les connexions.
- [x] Valider les nouveaux réglages avec Ollama et ComfyUI réels sur un cas à trois personnages, puis comparer le rendu.
- [ ] Vérifier la pertinence des observations de visibilité, contacts et incertitude sur plusieurs croquis.
- [ ] Confirmer que les rôles spatiaux n'introduisent pas de duplication ni de confusion.
- [ ] Vérifier le comportement du cache après mise à jour ; cache persistant et optimisation du budget restent à développer.

| Priorité | Sujet | Composants concernés |
| --- | --- | --- |
| Haute | Conservation stricte des caractéristiques canoniques | `staged.py`, profils, synthèse |
| Haute | Filtrage des valeurs d'absence inutiles | `staged.py`, `prompts.py` |
| Haute | Exploitation des rôles spatiaux régionaux | `staged.py`, construction régionale |
| Haute | Distinction entre membres visibles, occultés et supposés | `RPG Sketch Analyzer`, synthèse |
| Haute | Analyse des contacts et préservation des détails anatomiques visibles | `RPG Sketch Analyzer`, synthèse |
| Moyenne | Validation des accessoires permanents | Analyse d'identité, synthèse |
| Moyenne | Réduction des répétitions dans les prompts | Construction des prompts |
| Moyenne | Cache persistant des identités | Analyse d'identité |
| Basse | Optimisation du budget de contexte Ollama | `ollama_local.py`, paramètres VLM |

### P1 — Préserver les faits canoniques

- [ ] Étudier un réglage `identity_preservation` avec modes concis et strict, sans modifier silencieusement les comportements historiques.
- [ ] Préserver les traits visuels distinctifs explicitement fournis : longueur, texture et volume des cheveux, yeux, morphologie, marques et accessoires d'identité.
- [ ] Empêcher les observations incertaines de remplacer les faits explicites ; ne pas inventer les informations absentes.
- [ ] Distinguer les faits non visibles dans le cadrage des caractéristiques visuelles perdues par erreur.
- [ ] Ajouter des diagnostics comparant profil, analyse, synthèse et prompt régional final.

Critère : les faits visuels canoniques restent présents en mode strict, les tenues de référence ne sont pas réinjectées et le mode manuel conserve son comportement.

### P1 — Nettoyer les valeurs d'absence

- [ ] Filtrer les champs entiers tels que `none`, `none visible`, `not visible`, `unknown`, `not specified`, `not applicable`.
- [ ] Appliquer le nettoyage aux détails régionaux et aux prompts finaux, avant l'encodage.
- [ ] Préserver les indications utiles d'occlusion, les descriptions négatives explicites et les triggers exacts, même si leur texte ressemble à une valeur d'absence.

Critère : aucun champ d'absence isolé inutile dans les prompts, sans perte d'informations visuelles utiles.

### P1 — Exploiter les rôles spatiaux

- [ ] Intégrer les rôles visuels fiables aux prompts régionaux, sans dupliquer les descriptions complètes.
- [ ] Préserver les positions relatives à l'image et leur cohérence avec les masques et le croquis.
- [ ] Ne jamais déduire une position de l'ordre A–F ; signaler les rôles ambigus.
- [ ] Maintenir l'isolation des triggers et l'absence de noms/identifiants de slots dans les champs globaux.

Critère : comparer avec/sans rôles spatiaux à paramètres constants ; mesurer la fidélité des placements et les éventuels effets de duplication.

### P1 — Visibilité, occultations et contacts anatomiques

- [ ] Distinguer les éléments clairement visibles, partiellement occultés et indéterminables dans l'analyse du croquis.
- [ ] Ne pas inventer la position d'un membre masqué ni transformer une hypothèse en instruction de pose.
- [ ] Décrire les contacts visibles entre les mains : superposition, prise, séparation et appartenance à un personnage lorsque celle-ci est identifiable.
- [ ] Préserver les détails anatomiques observables, notamment la position des articulations, les contours des membres et les textures naturelles, sans les confondre avec des vêtements.
- [ ] Transmettre les informations fiables à la synthèse, signaler les ambiguïtés dans les diagnostics et préserver les surcharges manuelles.

Critère : sur des croquis génériques aux silhouettes superposées, les descriptions ne contiennent pas de membres inventés ni de contacts contradictoires. Les tests de fidélité visuelle restent nécessaires ; la validation textuelle ne garantit pas une anatomie correcte au rendu.

### P2 — Accessoires et concision

- [ ] Distinguer les accessoires d'identité explicitement établis des accessoires temporaires observés sur un portrait.
- [ ] Empêcher la propagation d'un accessoire non justifié par le profil, le récit ou le croquis.
- [ ] Dédupliquer les tags redondants sans écraser des détails distincts ni les syntaxes ou triggers exacts.
- [ ] Examiner la longueur des prompts CLIP et conserver la priorité des instructions essentielles.

### P2 — Cache persistant (facultatif)

- [ ] Concevoir un cache local sur disque, désactivé par défaut et activable explicitement.
- [ ] Prévoir invalidation par image, faits, modèle, options, version du prompt et révision du cache ; limite de taille, purge et gestion des erreurs.
- [ ] Ne pas stocker de portraits, de récits ou de journaux sensibles ; conserver uniquement les données d'identité nécessaires avec consentement.
- [ ] Exclure les fichiers de cache du versionnement et maintenir les profils manuels comme alternative.

### P3 — Optimiser Ollama

- [ ] Mesurer les tokens, durées et la VRAM en fonction du nombre de personnages et des résolutions.
- [ ] Comparer des budgets de contexte et de sortie inférieurs aux valeurs actuelles (16384 / 4096) sans réintroduire de troncatures.
- [ ] Préserver les schémas stricts, les retries bornés, la séparation des appels et la libération de VRAM avant le sampling.

## v0.5.1 / Engine v2.4.1 — Export des diagnostics

- [x] Premier test réel v0.5 à trois personnages : mode strict, rôles spatiaux et filtrage d'absence constatés dans les sorties ; rendu généré. Des approximations de pose et de visibilité persistent.
- [x] Ajouter un interrupteur d'export Markdown local des neuf diagnostics ; six tests CPU réussis et migration non destructive vérifiée.
- [x] Export Markdown activé et répété en conditions réelles ; désactivation confirmée lors du test V4 (aucun fichier produit, rendu préservé).
- [ ] Confirmer les observations d'occultation sur plusieurs croquis ; ne pas assimiler le test réel à une validation anatomique générale.

## v0.6 / Engine v2.5 — Contrôle graphique et anatomie

Le premier rendu graphique de référence a été obtenu ; les tests suivants doivent conserver une comparaison contrôlée.

- [x] Comparaison initiale de Scribble : force 0.80 / fin 0.65, force 0.80 / fin 0.85, puis force 1.00 / fin 0.85 (début 0.00). La dernière configuration est visuellement la plus fidèle sur le cas testé, sans supprimer les défauts anatomiques. Ne pas généraliser ces valeurs ni modifier les valeurs par défaut sans autres essais.
- [x] Test C : la correction négative régionale ciblée a supprimé l'artefact de texture observé ; déformations résiduelles des visages et incohérences des membres/mains. Référence finale de la v2.3 sur ce cas uniquement.
- [x] Essais manuels DWPose global/régional, Lineart Realistic/Coarse/Anime/AnyLine et Depth Anything V2 Base/Large sur un cas à trois personnages. DWPose régional améliore la carte, sans gain anatomique démontré au sampling ; M5 (Scribble 1 / Lineart .3) et DPT5 (Depth 1 / Lineart .3) références provisoires ; Depth seul efficace sur le test corrigé. Comparaison visuelle, réglages graphiques non exportés dans les anciens rapports.
- [x] Implémenter les quatre cartes automatiques/manuelles, OpenPose régional A–F par isolation et fusion screen, presets et aperçu facultatif (v0.6 bêta).
- [x] Implémenter snapshot graphique soumis dans le Markdown ; les paramètres effectivement exécutés et durées GPU restent à instrumenter.
- [x] Validation réelle partielle de v0.6 : import/migration et conservation des réglages personnels, reproduction visuelle des références M5 et DPT5 par les presets automatiques, export des réglages soumis, cartes DWPose globales et régionales produites.
- [x] V1 : carte Lineart manuelle validée sur une génération ; reproduction visuelle de la référence M5.
- [x] V2 / V2 bis : preset Custom et réglages individuels validés, reproduction visuelle de V1 après correction de la force Scribble à 1.00.
- [x] V3 : preset Disabled prioritaire sur les toggles individuels ; contrôle spatial absent comme attendu, sans garantir le nombre de personnages.
- [x] V4 : désactivation du Debug confirmée, sans régression visuelle.
- [x] Nettoyage du workflow personnel vérifié dans le rapport : ancien Apply/Loader supprimés, sources manuelles encore utiles conservées.
- [x] V5 / V6 : Scribble Only validé en session chaude puis froide ; seule l'application de Scribble est enregistrée, aucun calcul Lineart, Depth ou DWPose observé pendant la génération. Les logs ne constituent pas une trace exhaustive de tous les nœuds.
- [x] V6 : mémoire GPU mesurée sur la configuration cible de 16 Go (voir bilan ci-dessous).
- [ ] Exécuter la suite complète des tests CPU v0.6, y compris les migrations et le nettoyage ; validation fonctionnelle réelle distincte des tests automatisés.
- [ ] Recadrage régional, détecteur par personnage et fusion structurée POSE_KEYPOINT : pistes expérimentales non livrées, regroupées avec RPG Pose Refinement ci-dessous.
- [ ] Ajouter le mode visual_strict et une validation des contradictions anatomiques ; ne pas inventer les membres masqués.
- [x] Ajouter les aperçus des cartes ControlNet ; détection globale et régionale DWPose vérifiée visuellement sur un cas à trois personnages.
- [ ] Étendre l'évaluation visuelle des cartes à plusieurs scènes génériques, avec contrôle des articulations, des contours et des occultations.
- [ ] Étudier un prétraitement facultatif des croquis : réduction des hachures et des traits parasites sans supprimer les contours, les détails utiles des mains et des vêtements. Comparer les cartes et les rendus avec/sans filtrage ; conserver l'image originale.
- [ ] Vérifier la compatibilité SDXL des préprocesseurs et modèles, et la fiabilité des cartes sur des silhouettes superposées.
- [ ] Vérifier la préservation du ratio d'aspect du croquis lors du redimensionnement vers le VLM et lors de l'adaptation à la résolution de génération ; éviter les déformations et contrôler l'alignement des masques. Distinguer le padding de l'analyse du redimensionnement ControlNet.
- [x] Mesurer la VRAM en Scribble Only (3 slots actifs, 960 × 1056, 30 étapes, GPU 16 Go).
- [ ] Étendre les mesures aux autres ControlNet individuels et combinés, aux configurations 0–6 et aux différentes résolutions.
- [ ] Améliorer les diagnostics de masques (aperçus, dimensions, couverture et chevauchements).
### Bilan de clôture fonctionnelle — 13 décembre 2026

Campagne V1–V6 terminée sur un cas à trois personnages. La v2.5 / v0.6 reste une bêta : tests CPU complets et couverture des autres scènes/configurations ouverts. Les références M5 et DPT5 sont des références visuelles, pas des garanties générales de qualité.

| Mesure Scribble Only | Valeur |
| --- | ---: |
| Durée session chaude (V5) | 120,58 s |
| Durée session froide (V6) | 188,38 s |
| Sampling V6 | ~99 s / 30 étapes |
| Mémoire GPU totale | 16 376 Mio |
| Pic observé V6 | 14 979 Mio (91,5 %) |
| Marge minimale observée | 1 397 Mio |
| Température maximale | 69,41 °C |

Mesure globale GPU par nvidia-smi, 649 échantillons espacés d'environ une seconde, incluant le système et les autres processus ; un pic entre deux mesures peut ne pas être capturé. DynamicVRAM actif, aucune erreur mémoire pendant cette génération. Le journal de session froide confirme l'application de Scribble à 1.00, début 0.00, fin 0.85 ; les autres applications ne sont pas enregistrées. Aucun journal, CSV brut, image ou profil privé n'est publié. La marge mémoire observée ne garantit pas la possibilité d'ajouter des modèles simultanément.

## v0.7 / Engine v2.6 — Retouches locales

Prochaine étape de développement après clôture fonctionnelle v0.6 : Face Detailer régional, puis Hand Detailer et inpainting facultatifs. Exécuter les tests CPU en attente avant de modifier le moteur de rendu. Privilégier des retouches séquentielles, facultatives et désactivées par défaut, avec conservation de l'image de base, plutôt que des traitements simultanés compte tenu du budget VRAM. Les essais précédents montrent que des occultations intentionnelles peuvent être confondues avec des défauts ; une retouche automatique systématique n'est pas souhaitable.

- [x] Implémenter la première branche de détection facultative CPU YuNet, association spatiale conservatrice aux masques A–F, aperçu annoté et rapport local (v0.7 alpha 1). Aucun changement du rendu.
- [x] F1–F8 sur un cas à trois personnages : seuils, ambiguïtés, doublons, absence de détection, désactivation à chaud et performance (~0,4–0,5 s avec cache) validés ; F8 révèle des frontières imparfaites.
- [x] Alpha 2 : implémenter aperçu des régions, construction conservatrice des masques faciaux, retouches séquentielles expérimentales par slot approuvé, diagnostics facultatifs et migration non destructive.
- [x] FM1–FM3 : aperçus et marges vérifiés sur un cas ; fragments isolés possibles malgré les protections. Correctif FM5 par composantes connexes implémenté, diagnostic et migration en place.
- [x] FM5 OFF/ON, FM4 et suite CPU (70/70 avant consolidation) validés sur le cas de référence.
- [ ] Étendre la détection à d'autres compositions.
- [ ] Tester le Face Detailer avec conditionnement propre à chaque personnage (identité, expression, LoRA et masque), retouche localisée et intensité configurable ; comparer avec/sans retouche sur une même image de départ.
- [ ] Conserver le rendu global, les accessoires distinctifs, les expressions demandées et les pixels hors région de retouche ; prévoir désactivation et correction manuelle des régions ambiguës.
- [ ] Évaluer Hand Detailer et inpainting séparément, uniquement pour les défauts visibles confirmés ; ne pas révéler les doigts ou membres intentionnellement occultés.
- [x] Exporter les paramètres de retouche et les régions sélectionnées dans les diagnostics locaux ; distinguer la configuration soumise de l'exécution réelle.
- [x] FD1–FD6 : sampling individuel, denoise, feather, trois retouches séquentielles, pic GPU global sur ce passage et désactivation sans retouche rapportée.
- [ ] Vérifier le déchargement/réemploi des modèles et la mémoire à froid / six slots.
- [ ] Validation réelle élargie avant version stable ; aucune campagne supplémentaire intercalée à la demande utilisateur.

Validation fonctionnelle du 14 décembre 2026 : F1–F8, FM1–FM5 et FD1–FD6 exécutés sur un cas à trois personnages ; 70 tests CPU réussis avant cette consolidation. FM5 retire 418 pixels isolés sans changer A/B ; FD5 : 17,805 s pour trois retouches, pic GPU global échantillonné 7 152 / 16 376 Mio (base potentiellement en cache). FD6 : disabled_or_no_approval, aucune retouche, égalité visuelle seulement. Réglages initiaux révisés : guards 5/10, feather 16, couverture .25, filtre ON, denoise .45, steps 16, CFG 5, taille 512, padding .35. Correction plus visible à .45 mais qualité non garantie. Détecteur, builder, detailer et approbations restent OFF par défaut. Limites : alignement, microdétails, hooks LoRA non isolés, égalité exacte hors masque non mesurée en réel, couverture 0–6 et pipeline à froid non validés. Version alpha 2 conservée.

Prochaine priorité de développement : Hand Detailer, après consolidation alpha 2.

- [x] Implémenter le prototype de sélection manuelle et association régionale des mains (validation en attente).
- [x] H1–H3 : vérifier désactivation, attribution de plusieurs mains et ambiguïtés.
- [ ] Détection automatique sur le rendu, construction des masques et sampling régional.
- [ ] Envisager l'upscaling après stabilisation du rendu de base.

## v0.8 / Engine v2.7 — IP-Adapter régional

- [ ] Évaluer IP-Adapter régional avec LoRA et masques, sur des illustrations génériques.

## v0.9 / Engine v2.8 — Ergonomie et performances

- [ ] Optimiser VRAM, cache, migration et interface ; mesurer au lieu de supposer.

## v1.0 / Engine v3.0 — Stabilisation

- [ ] Validation réelle 0–6, documentation et régressions avant version stable.

## Recherche différée — RPG Pose Refinement (version cible à déterminer)

Ne bloque ni v0.7 / Engine v2.6 ni les autres étapes de livraison. La complétion intégrale d'un squelette n'est pas l'objectif : la fusion régionale actuelle fournit déjà davantage de points visibles que le détecteur global sur le cas étudié, mais un gain au rendu n'est pas démontré.

- [ ] Exploiter les coordonnées et scores de confiance de POSE_KEYPOINT lorsque le format et la version du préprocesseur le permettent ; préserver les résultats bruts.
- [ ] Associer les points aux personnages par masques régionaux, sans fusionner leurs identités ; étudier recadrage avec restitution des coordonnées d'origine.
- [ ] Filtrer les points aberrants et corriger les articulations mal localisées ; préserver les points fiables.
- [ ] Étudier une complétion 2D conservatrice des articulations visibles manquantes, avec contraintes anatomiques et, si utiles, cartes Depth/Lineart alignées.
- [ ] Distinguer visible, occulté, hors champ et incertain ; ne pas dessiner de membre entièrement masqué ni imposer d'hypothèse non fiable au ControlNet.
- [ ] Prévoir un aperçu différenciant points détectés, corrigés et estimés, des diagnostics et une validation manuelle facultative.
- [ ] Conserver le module désactivé par défaut et la carte brute comme alternative. Mesurer l'apport sur plusieurs scènes génériques (combat, portage, acrobatie), avec comparaison contrôlée des cartes et rendus.
- [ ] N'étudier IK avancée ou reconstruction 3D qu'en cas de bénéfice démontré.

## Critères transversaux de validation

- [ ] Ajouter des tests unitaires ciblés pour chaque changement ; exécuter `python -m unittest discover -s RPG_Illustration_Nodes/tests -v`.
- [ ] Vérifier les cas sans personnage, solo et multi-personnages, les entrées facultatives et les onze champs JSON.
- [ ] Préserver les identifiants des nœuds historiques, la compatibilité des workflows et les réglages locaux lors des migrations.
- [ ] Vérifier les liens du graphe, les types, les indices de ports et les branches paresseuses.
- [ ] Distinguer tests CPU simulés, appels Ollama réels et générations GPU réelles dans les rapports.
- [ ] Mettre à jour README et CHANGELOG à chaque livraison ; tenir cette roadmap à jour selon les résultats.
- [ ] N'utiliser que des exemples génériques non sensibles dans le dépôt public ; ne pas versionner les profils personnels, images, masques, modèles ou journaux locaux.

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

### 2026-12-15 — Intégration Face + Hand Detailer par migration du graphe
- scripts/integrate_detailers_v7.py chaîne la sortie Face Detailer vers Hand Detector, Hand Mask Builder et Hand Detailer. Ajoute un second Face Detector dédié à la protection sur l'image après retouche faciale, copie ses paramètres et sources scène/masques, enabled=True ; détecteur facial initial inchangé. Les contrôles de digest existants restent actifs. Aucun nouveau nœud Python, aucune modification du sampling. Bypass indépendants via enabled=False, pas via bypass graphique. La sortie Hand Detailer devient sortie finale ; aperçus et sauvegardes existants conservés, titres finaux actualisés. Le rendu principal et les sorties intermédiaires restent disponibles. Migration atomique en place, contrôle des liens et cycles, refus des structures inattendues, réexécution sans modification sur graphe intégré reconnu. Réinitialise enabled=False et approved_hands=[] uniquement pour Hand Detailer afin de ne pas réutiliser les anciens IDs. Réglages des deux détecteurs faciaux copiés, à maintenir cohérents si modifiés ensuite. Workflow canonique inchangé.
- Protocole FH1 : deux Detailers OFF, vérifier sortie finale et rapports sans retouches. FH2 : Face Detailer ON, approbation d'un slot facial éligible après revue du plan (A ou B selon rapport), Hand Detailer OFF ; activer aperçu/rapport du Hand Mask Builder, vérifier nouveau plan sur image corrigée et protections, relever ID main B si éligible. FH3 : mêmes réglages faciaux, Hand Detailer ON avec seul ID courant revu, vérifier deux rapports completed et sortie finale, aucune région ambiguë approuvée ; si plan change, ne pas réutiliser ID aveuglément. FH4 : Face Detailer OFF, vider approbation main, revoir plan sur image de base puis approuver ID courant éligible ; vérifier visage sans retouche et main seule. Puis suite CPU existante 96 (aucun nouveau test ajouté à cette étape). Pas de répétition des campagnes antérieures. Code migration non exécuté sur workflow personnel ; pas de garantie de VRAM ni de qualité graphique, pas de verrouillage cryptographique des approbations aux IDs. Aucune donnée privée publiée.

### 2026-12-18 — AA1: conservative anatomical body assignment (implemented, runtime pending)
- AA1 code added: optional DWPose body keypoints in existing automatic Hand Detector (`body_for_assignment=False` by default), new `RPGAnatomicalAssignment` node (OFF by default) with image/face/hand/mask consistency checks and per-person A–F diagnostic assignment. Head/face proximity, neck/shoulders/hips and regional masks provide conservative evidence, with abstention on duplicate/conflicting candidates. Six slots remain independent. Output is a report and structured association only: **no face or hand reassignment, no Detailer sampling and no fabricated invisible hands**.
- Canonical workflow AA1 branch attached after the existing face-protection detector; debug ZIP accepts `anatomical_assignment_report`. Personal workflow upgrade is local via `python scripts/add_anatomical_assignment_aa1.py <workflow.json>` (atomic, refuses unexpected graphs), not performed by the GitHub commit. Canonical graph consistency / no cycle validated in JavaScript during editing; native ComfyUI loading and DWPose body payload still unverified.
- Synthetic CPU unit tests added but not executed; no new generation/campaign claimed. AA1 validation: current render, detailers OFF, automatic hand detection and body_for_assignment ON, AA1 ON, ZIP ON, unchanged graphical preset. Review uncertain bodies without overriding identity by proximity alone. Verify that masks and pose share the frame and that face/hand detectors use the same post-face image. A legitimate unassigned result is safer than a forced match.
- Next pending increments: AA2 (single face / slot reconciled only after AA1 evidence validated), AA3 (up to two hands / slot with wrist–elbow–shoulder continuity and dedup), AA4 occultation/ambiguity, AA5 approved mask/detailer integration, AA6 multi-subject end-to-end validations. None of AA2–AA6 is implied by the AA1 commit.
