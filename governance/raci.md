# Matrice RACI — Projet Golden Record (ASA Tech)

- **R (Responsible) :** exécute la tâche.
- **A (Accountable) :** approuve et porte la responsabilité finale (**un seul A par activité**).
- **C (Consulted) :** consulté avant décision.
- **I (Informed) :** informé du résultat.

| Activité de gouvernance / pipeline | Adam HAMDI<br>*(Owner & Lead)* | Ayoub TIR<br>*(Steward)* | Selim ABOULEILA<br>*(Custodian)* | Khalil HAOUARI<br>*(Quality & Privacy)* |
| :--- | :---: | :---: | :---: | :---: |
| Définition de la politique MDM et des seuils (`mdm_policy.md`, `rules.yaml`) | **A / R** | C | C | C |
| Standardisation et retrait des 8 doublons exacts (`standardise.py`) | I | C | I | **A / R** |
| Entraînement Splink et génération des candidats (`match.py`, `review_queue.csv`) | I | I | **A / R** | C |
| Revue humaine des paires ambiguës (`merge_decisions.csv`) | **A** | **R** | I | I |
| Approbation finale des fusions (`approver` dans `merge_decisions.csv`) | **A / R** | C | I | I |
| Échantillonnage et étiquetage de vérité terrain (`labelled_pairs.csv`) | I | **A / R** | C | C |
| Construction du Golden Record, crosswalk et commandes (`build_master.py`) | I | I | **A / R** | I |
| Mesure Précision / Rappel et rapport qualité (`evaluate.py`, `quality_report.md`) | I | C | I | **A / R** |
| Classification des données et contrôle zéro PII (`classification_matrix.csv`, `check_no_pii.py`) | C | I | I | **A / R** |
| Glossaire métier et dictionnaire des sorties (`glossary.md`, `data_dictionary.csv`) | C | **A / R** | I | I |
| Procédure d'annulation d'une fusion (*Unmerge*) | **A** | **R** | **R** | I |