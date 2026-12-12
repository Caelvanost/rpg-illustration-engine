# RPG Illustration Engine

Moteur local d’illustration fantasy pour ComfyUI, conçu pour des scènes de jeu de rôle de zéro à six personnages. Version initiale du dépôt : **workflow v2.3 bêta / custom nodes v0.4 bêta**.

## Architecture

Portraits → analyse d’identité individuelle (cache RAM) ; croquis → analyse indépendante des vêtements, poses et composition ; récit + direction artistique + analyses → synthèse textuelle → validation JSON → prompts régionaux → LoRA Hooks et masques → ControlNet facultatifs → SDXL.

Les portraits servent à l’identité, le croquis et les instructions de scène aux tenues et aux postures. Les identifiants LoRA exacts sont isolés dans leurs champs régionaux. Le moteur Ollama est local (HTTP loopback uniquement), avec schémas JSON, retries bornés et diagnostics. Aucun service cloud n’est requis.

## Organisation

- `RPG_Illustration_Nodes/` : extension Python, documentation, changelog et tests.
- `Workflows/RPG Illustration Engine.json` : workflow ComfyUI v2.3, modèle neutralisé.
- `AGENTS.md` : contexte technique et règles de contribution pour les agents IA.

## Installation

1. Installer ComfyUI et Ollama ; dans Ollama, disposer du modèle `qwen3-vl:8b-instruct` (`ollama pull qwen3-vl:8b-instruct`). Démarrer le serveur local.
2. Copier `RPG_Illustration_Nodes/` dans `ComfyUI/custom_nodes/`. Sauvegarder une éventuelle ancienne version en dehors de ce dossier. Redémarrer ComfyUI.
3. Le workflow utilise également les primitives Crystools, Show Text (`pysssss`) et `JsonExtractString` (vérifier le fournisseur du nœud dans ComfyUI Manager). Le client v0.4 ne nécessite plus le plugin ComfyUI-Ollama. Aucun paquet Python supplémentaire au-delà de ComfyUI, PyTorch et Pillow pour les nœuds RPG.
4. Importer `Workflows/RPG Illustration Engine.json`. Remplacer les références `example.png` par un fichier local valide dans chaque Load Image ; même une branche inactive peut être validée par ComfyUI. Aucun portrait, masque, poids ou checkpoint n’est fourni. Sélectionner un checkpoint Illustrious XL/SDXL et, si nécessaire, les LoRA et ControlNet compatibles installés localement.
5. Tester les sorties texte avant le rendu : un profil manuel générique est prérempli en A, les autres slots et contrôles visuels sont désactivés. `Save Image` est en mode mute. Pour utiliser plusieurs personnages, sélectionner leurs profils, noms, triggers et LoRA, dessiner les masques de chaque silhouette, vérifier les prompts puis réactiver `Save Image` (Ctrl+M).

Réglages initiaux : portraits 512 px, croquis 1024 px, Ollama 16384 tokens de contexte / 4096 de sortie ; génération 960 × 1056, 30 étapes, CFG 5.5, dpmpp_2m / karras. Ces valeurs sont expérimentales. Les ControlNet Lineart, OpenPose/DWPose et Depth sont précâblés mais nécessitent des cartes et modèles compatibles ; ils sont désactivés par défaut. Voir [la documentation de l’extension](RPG_Illustration_Nodes/README.md).

## Tests et limites

Depuis la racine, avec Python/PyTorch/Pillow disponibles :

```sh
python -m unittest discover -s RPG_Illustration_Nodes/tests -v
```

Les 30 tests unitaires CPU couvrent notamment les combinaisons de slots, les schémas JSON, le cache et le routage simulé. Le workflow est une bêta : exécution réelle de v0.4 dans ComfyUI/Ollama, rendu GPU et consommation mémoire à valider. Les LoRA peuvent conserver des biais vestimentaires ; le guidage spatial ne garantit pas l’anatomie. IP-Adapter, detailers et upscale restent des pistes futures. Le dépôt ne contient pas les ressources privées ni les poids de modèles.
