# Week 12 deployment spike: provider comparison

Terms checked 30 December 2026. Re-check before relying on them.

## Hosted LLM
| Option | Free plan | Source |
|---|---|---|
| Groq | gpt-oss-20b: 10 requests/min, 100/day, 8K tokens/min, 200K tokens/day | https://console.groq.com/docs/rate-limits |

Chosen for the spike: Groq `openai/gpt-oss-20b`. It is a different model from local llama3.2,
and thesis text goes to a third party. Other LLM providers were not compared in depth.

## Hosting
| Option | Finding | Source |
|---|---|---|
| Render free | 512 MB RAM; expected too small for torch and three embedding models | https://render.com/docs/free |
| Hugging Face Spaces | Creating a Docker or Gradio Space now needs a paid plan | https://huggingface.co/docs/hub/en/spaces-overview |
| Google Cloud Run | Monthly free tier, but needs a billing account | https://cloud.google.com/run/pricing |
| GitHub Codespaces | 120 core-hours/month free on personal accounts | https://docs.github.com/en/billing/concepts/product-billing/github-codespaces |

Chosen for the spike: Codespaces. It is a development machine, not a public host.
The production host is still open.

## News
| Option | Free plan | Source |
|---|---|---|
| NewsAPI.org | Development only, 24-hour delay, 100/day | https://newsapi.org/pricing |
| GNews | Non-commercial, 12-hour delay, 100/day | https://gnews.io/pricing |
| Currents | 250/day, 20 results, commercial use with attribution (third-party summary) | https://parallel.ai/articles/best-free-news-api |

Proposed for deployment: Currents, after checking its own terms page. Not implemented.
The spike uses NewsAPI, on a development machine only.

## Result of the end-to-end run
One holding (TCS.NS) ran end to end in GitHub Codespaces with `LLM_PROVIDER=api`,
Groq `openai/gpt-oss-20b` and NewsAPI. Result: 0 errors, thesis verdict HOLDS.
Full log: `docs/validation/week12_cloud_run.txt`. The "calling Ollama (llama3.1)" lines
in it are hard-coded labels; the LLM calls went to Groq.

An earlier attempt failed with 401 Unauthorized because of a wrong API key.

### What the run does not show
- No news reached any agent. The Thesis Agent fetched 39 articles and kept 0 at
  threshold 0.5 (highest score 0.3202). Market Intelligence and Early Warning kept
  0 of 5 at threshold 0.3.
- Both texts wrongly imply there was no relevant news. The thesis reasoning cites a
  "lack of recent negative news" and the market summary says there were no new
  headlines, although H-1B registration headlines had been fetched and filtered out.
  HOLDS therefore rests on fundamentals only.
- The relevance thresholds have not been validated on real headlines (issue 5).
- It does not measure verdict quality, run time, or more than one holding.
