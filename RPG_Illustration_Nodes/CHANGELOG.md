# Changelog

## v0.6 beta — workflow cleanup
- Regroupe preset, étages/toggles intégrés, cartes et aperçus. Nettoyage non destructif des copies personnelles migrées ; conservation des sources de cartes encore connectées.
- Aucun changement des nœuds Python de rendu. Vérification du graphe public ; script et import à tester.

## v0.6 beta
- Préprocesseurs automatiques/manuels optionnels ; OpenPose régional expérimental par masques A–F, fusion screen.
- Presets Multi-ControlNet avec valeurs effectives et mode Custom rétrocompatible.
- Workflow v2.5 : 114 nœuds, 181 liens, 15 groupes ; aperçu par carte, tous désactivés/mutés par défaut.
- Export des réglages graphiques soumis dans le Markdown ; console pour les applications ControlNet réussies.
- Tests CPU ajoutés, non exécutés dans cette session ; vérification structurelle du graphe (liens et DAG). Validation réelle v2.5 à faire.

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
