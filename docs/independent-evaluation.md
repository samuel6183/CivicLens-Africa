# Independent usability and retrieval evaluation

## Purpose
Assess whether external users can locate official publications and interpret economic indicators. No users or institutional endorsements have been obtained yet.

## Pilot protocol
Recruit five consenting volunteers (researchers, students or analysts). Ask them to locate the budget policy statement, locate the economic survey, export an indicator CSV, and identify the source and latest available year. Record task completion, elapsed seconds, errors and a 1–5 ease-of-use rating. Record only anonymous participant IDs; do not collect names, emails or confidential information. Obtain consent and explain voluntary participation.

## Retrieval benchmark
Before evaluating the ranking system, freeze a version of the document catalogue and have an independent reviewer label relevance for at least 20 diverse queries. Include queries with no relevant record. Report precision@3, recall@3, MRR and no-match accuracy separately. Do not tune on the final test queries. Compare literal keyword matching with TF-IDF before investing in transformer embeddings. Six metadata records are insufficient to establish broad retrieval effectiveness.

## Results template
| Anonymous ID | Task | Completed (Y/N) | Seconds | Errors | Ease 1–5 |
|---|---|---|---|---|---|
| | | | | | |

Report denominators, failure cases, limitations and actual participant counts. Do not portray internal testing as independent validation. 
