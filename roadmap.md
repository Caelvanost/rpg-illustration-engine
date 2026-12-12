# Roadmap — RPG Illustration Engine

Dernière mise à jour : 12 décembre 2026.

Ce document centralise les améliorations à développer. Les priorités et les versions cibles sont indicatives ; les cases ne sont cochées qu'après validation effective. Voir [AGENTS.md](AGENTS.md) pour les invariants techniques et les règles de contribution.

## État actuel — Nodes v0.4 bêta / Engine v2.3 bêta

- [x] Séparation des analyses de portraits, de croquis et de la synthèse textuelle.
- [x] Profils permanents automatiques/manuels et surcharges de scène.
- [x] Client Ollama local avec schémas JSON, retries bornés et diagnostics.
- [x] Premier test réel de la chaîne VLM avec trois personnages : cinq appels réussis dès la première tentative, aucune troncature constatée, onze champs finaux et triggers correctement isolés.
- [x] Réduction constatée de la contamination des tenues par les portraits dans les prompts.
- [ ] Confirmer la fidélité au croquis par comparaison visuelle et valider le rendu graphique réel de cette version.
- [ ] Vérifier les hits du cache d'identité sur une deuxième exécution et après modification de la scène.
- [ ] Étendre la validation réelle aux configurations de zéro à six personnages, avec/sans croquis et références.

## v0.5 — Fiabilité des prompts et préservation de l'identité

| Priorité | Sujet | Composants concernés |
| --- | --- | --- |
| Haute | Conservation stricte des caractéristiques canoniques | `staged.py`, profils, synthèse |
| Haute | Filtrage des valeurs d'absence inutiles | `staged.py`, `prompts.py` |
| Haute | Exploitation des rôles spatiaux régionaux | `staged.py`, construction régionale |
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

## Étape suivante — Fidélité graphique et anatomie

À aborder après la validation du moteur graphique de référence.

- [ ] Comparer les réglages de force et de fin d'application de Scribble à seed, prompts et résolution identiques.
- [ ] Tester Lineart pour les contours et détails vestimentaires, OpenPose/DWPose pour les articulations, Depth pour la profondeur et les occultations.
- [ ] Intégrer des préprocesseurs et cartes de contrôle inspectables ; vérifier leur compatibilité SDXL et leur fiabilité sur des croquis aux silhouettes superposées.
- [ ] Garder chaque ControlNet facultatif et mesurer le coût VRAM, individuellement puis en combinaison, sur une configuration cible de 16 Go.
- [ ] Améliorer les diagnostics de masques (aperçus, dimensions, couverture et chevauchements).
- [ ] Évaluer les IP-Adapter régionaux pour la fidélité des identités, indépendamment des LoRA.
- [ ] Évaluer les retouches locales : Face Detailer, Hand Detailer et inpainting régional.
- [ ] Envisager l'upscaling après stabilisation du rendu de base.

Ces pistes sont expérimentales. Les modules ControlNet supplémentaires sont préparés dans le workflow, mais leurs modèles, cartes et performances réelles restent à valider.

## Critères transversaux de validation

- [ ] Ajouter des tests unitaires ciblés pour chaque changement ; exécuter `python -m unittest discover -s RPG_Illustration_Nodes/tests -v`.
- [ ] Vérifier les cas sans personnage, solo et multi-personnages, les entrées facultatives et les onze champs JSON.
- [ ] Préserver les identifiants des nœuds historiques, la compatibilité des workflows et les réglages locaux lors des migrations.
- [ ] Vérifier les liens du graphe, les types, les indices de ports et les branches paresseuses.
- [ ] Distinguer tests CPU simulés, appels Ollama réels et générations GPU réelles dans les rapports.
- [ ] Mettre à jour README et CHANGELOG à chaque livraison ; tenir cette roadmap à jour selon les résultats.
- [ ] N'utiliser que des exemples génériques non sensibles dans le dépôt public ; ne pas versionner les profils personnels, images, masques, modèles ou journaux locaux.
