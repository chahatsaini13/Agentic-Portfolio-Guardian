---
language: en
library_name: sentence-transformers
pipeline_tag: sentence-similarity
base_model: sentence-transformers/all-MiniLM-L6-v2
license: cc-by-nc-sa-3.0   # PROPOSED: follows the training data; non-commercial
datasets: [takala/financial_phrasebank]
---
# contrastive-sentiment-v1

Embeddings for three-class financial sentiment by nearest centroid. The weights alone do
not output labels: centroids are built from labelled training sentences.
Fine-tuned from all-MiniLM-L6-v2 (Apache-2.0) with MultipleNegativesRankingLoss,
2 epochs, batch size 16, learning rate 2e-5, 7752 triplets from 3876 sentences.

## Training data
Financial PhraseBank (Malo et al., 2014, https://arxiv.org/abs/1307.5336),
`Sentences_50Agree`, licence CC BY-NC-SA 3.0. Commercial use needs the authors' permission.

## Evaluation (from the project's ADR 0006; not re-run for this card)
970 held-out PhraseBank sentences: 83.71% accuracy (generic base model 65.36%).
Macro-F1 not reported. Not evaluated on other datasets.

## Limitations
Sentence level only, not per company. Neutral is the majority class. Not investment advice.
