# Matrice RACI - Projet Golden Record (ASA Tech)

- R (Responsible) : realise la tache.
- A (Accountable) : valide et porte la responsabilite finale (un seul A par ligne).
- C (Consulted) : donne son avis avant decision.
- I (Informed) : informe du resultat.

| Activite | Adam HAMDI (Owner & Lead) | Ayoub TIR (Steward) | Selim ABOULEILA (Custodian) | Khalil HAOUARI (Quality & Privacy) |
| :--- | :---: | :---: | :---: | :---: |
| Politique MDM et seuils (`mdm_policy.md`, `rules.yaml`) | A / R | C | C | C |
| Standardisation et retrait des 8 doublons exacts (`standardise.py`) | I | C | I | A / R |
| Matching Splink et generation des candidats (`match.py`, `review_queue.csv`) | I | I | A / R | C |
| Revue humaine des paires ambigues (`merge_decisions.csv`) | A | R | I | I |
| Approval of manual merges (`approver` in `merge_decisions.csv`) | A / R | C | I | I |
| Apply automatic merges above 0.99 under policy version 2 | I | I | A / R | C |
| Echantillonnage et etiquetage des 100 paires (`labelled_pairs.csv`) | I | A / R | C | C |
| Construction du Golden Record, crosswalk et commandes (`build_master.py`) | I | I | A / R | I |
| Calcul Precision / Rappel et rapport qualite (`evaluate.py`, `quality_report.md`) | I | C | I | A / R |
| Classification des donnees et controle PII (`classification_matrix.csv`, `check_no_pii.py`) | C | I | I | A / R |
| Glossaire metier et dictionnaire des sorties (`glossary.md`, `data_dictionary.csv`) | C | A / R | I | I |
| Annulation d'une fusion (Unmerge) | A | R | R | I |

Automatic merges need no per-pair review by the Steward or approval by the Owner.
The Custodian applies the policy and keeps records of the merge method. Known
birth-date conflicts and `keep_separate` or `unsure` decisions prevent joins.
The Owner still owns the policy; manual merges still need approval.
