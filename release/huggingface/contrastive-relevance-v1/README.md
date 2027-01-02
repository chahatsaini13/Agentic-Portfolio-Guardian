---
language: en
library_name: sentence-transformers
pipeline_tag: sentence-similarity
base_model: sentence-transformers/all-MiniLM-L6-v2
license: apache-2.0   # PROPOSED - confirm before release
---
# contrastive-relevance-v1

Scores whether a news headline bears on an investment thesis (cosine similarity).
Fine-tuned from all-MiniLM-L6-v2 (Apache-2.0) with MultipleNegativesRankingLoss, 4 epochs.

## Training data
Hand-curated **synthetic** headlines for 8 Indian-equity theses, written for this
project and not scraped from NewsAPI (`data/contrastive/raw_theses_news.json`).
192 triplets. Data licence: **to be chosen by the authors** (suggested: CC BY 4.0).

## Evaluation (from the project's ADR 0003 and 0011; not re-run for this card)
- Leave-one-thesis-out average: 96.88% **triplet ranking** accuracy, not keep/drop
  accuracy at a threshold. Hard negatives: 93.75% average, weakest fold 75%.
- 100% on 20 held-out pairs belongs to a fixed-split model, **not** to these weights,
  which were trained on all 192 triplets and have no held-out score of their own.

## Limitations
Very small synthetic dataset, English, Indian equities. The app uses a 0.5 threshold;
in a 1 January 2027 cloud run it kept none of the articles for one holding.
Not investment advice.
