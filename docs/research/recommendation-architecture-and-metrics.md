# Recommendation architecture and production metrics (food delivery)

Research note for `restaurant-recommendation-system`. Technical body in English; section titles may use Portuguese where noted for readability. Every factual claim below cites a **primary source** (official blog, paper, job post, or file in this repo).

---

## 1. Resumo executivo

Large food-delivery recommenders are almost always **multi-stage funnels**: shrink millions of merchants/items to hundreds via **candidate generation** (retrieval, graphs, heuristics), **score** with discriminative models (GBDT, DNN, transformers), then **filter, blend, and reorder** under business rules, diversity, and exploration—often with **precomputed scores** served from low-latency stores at request time ([AWS/iFood platform](https://aws.amazon.com/pt/blogs/aws-brasil/como-ifood-desenvolveu-sua-nova-plataforma-de-recomendacoes/), [DoorDash homepage stages](https://careersatdoordash.com/blog/homepage-store-ranking-transformer/), [NVIDIA Merlin multi-stage diagram](https://dl.acm.org/doi/fullHtml/10.1145/3523227.3551468)).

**LLMs** in production today most often sit **beside** that funnel—not as the sole ranker: query understanding and taxonomy parsing ([iFood search](https://tech.ifood.com.br/en/engineering/how-does-ifoods-search-work/)), catalog enrichment agents ([iFood job: catalog qualification](https://job-boards.greenhouse.io/ifoodcarreiras/jobs/8960564002)), offline quality labels and recall paths ([Bing RecoDCG](https://earl-workshop.github.io/pdf/recsys2024-workshops_paper_29.pdf)), feature/taxonomy bridges ([DoorDash LLM silos](https://careersatdoordash.com/blog/doordash-llms-bridge-behavioral-silos-in-multi-vertical-recommendations/)), and **grounded natural-language** layers. End-to-end **generative recommendation** (LLM emits item IDs) is an active research paradigm but still competes on cost, latency, and catalog scale with two-stage discriminative stacks ([LREC generative-rec survey](https://aclanthology.org/2024.lrec-main.886.pdf)).

**Production metrics** combine offline ranking quality (accuracy, NDCG, AUC—when debiased), online A/B on **CTR, conversion (order/session), GMV/revenue**, diversity, latency SLOs, and—when LLMs touch user text—**faithfulness/groundedness** and PII safety. iFood’s RED paper reports strong offline–online correlation for **unbiased** impression sampling ([arXiv RED](https://arxiv.org/html/2508.03670v1)); that is the exception industry-wide, not the rule.

**This repo** inverts part of the industry pattern: **coded retrieval + deterministic ranking**; an LLM only authors **wording** on a fixed feed ([`docs/adr/0001-coded-retrieval-and-sanitized-prompt.md`](../adr/0001-coded-retrieval-and-sanitized-prompt.md), [`docs/adr/0003-session-delivers-a-feed.md`](../adr/0003-session-delivers-a-feed.md)). Release gates are **code barriers + LangSmith fundamentação mean ≥ 0.90** ([`docs/release-experiments.md`](../release-experiments.md), [`docs/adr/0002-langsmith-experiment-is-the-release-gate.md`](../adr/0002-langsmith-experiment-is-the-release-gate.md))—closer to **LLM safety/grounding evals** than to CTR/GMV gates used at iFood/DoorDash scale.

---

## 2. Typical architecture layers

Industry home/search feeds decompose recommendation into stages with different latency and capacity budgets.

```mermaid
flowchart LR
  subgraph offline [Offline / nearline]
    CG[Candidate generation]
    TR[Train rankers]
    PRE[Batch predictions]
    PS[(Personalization / feature store)]
    CG --> TR --> PRE --> PS
  end
  subgraph online [Online request path]
    REQ[Session context]
    RET[Retrieval + rules]
    FIL[Filtering]
    R1[Scoring / LTR]
    R2[Rerank + blend]
    EXP[Exploration]
    UI[Feed UI]
    REQ --> RET --> FIL --> R1 --> R2 --> EXP --> UI
    PS -. precomputed scores .-> R1
  end
```

### 2.1 Candidate generation (retrieval)

**Role:** Reduce catalog from millions to hundreds–thousands of **eligible** candidates per user/context ([Merlin §2.1 Retrieval](https://dl.acm.org/doi/fullHtml/10.1145/3523227.3551468), [Google Cloud two-tower retrieval](https://docs.cloud.google.com/architecture/implement-two-tower-retrieval-large-scale-candidate-generation)).

Common mechanisms:

| Mechanism | Typical use | Primary sources |
| --- | --- | --- |
| Two-tower / matrix factorization + ANN | User–item similarity at scale | [Uber two-tower embeddings](https://www.uber.com/us/en/blog/innovative-recommendation-applications-using-two-tower-embeddings/), [Instagram Explore retrieval](https://engineering.fb.com/2023/08/09/ml-applications/scaling-instagram-explore-recommendations-system/) |
| Graph embeddings (LightGCN, UltraGCN, …) | Collaborative signal, cold start | [iFood UltraGCN blog](https://tech.ifood.com.br/en/data-ai/scaling-graph-based-recommendations-for-millions-of-users/) |
| Heuristics (trending, local popularity, geo) | Coverage, cold start, ops simplicity | [Instagram “heuristic sources”](https://engineering.fb.com/2023/08/09/ml-applications/scaling-instagram-explore-recommendations-system/) |
| Daily candidate sets per user | Cap offline compute | [iFood AWS: candidate generation → S3](https://aws.amazon.com/pt/blogs/aws-brasil/como-ifood-desenvolveu-sua-nova-plataforma-de-recomendacoes/) |

**Geo/delivery validity** is often part of retrieval, not a post-hoc fix: iFood search uses H3 hex matching before Elasticsearch queries ([iFood search](https://tech.ifood.com.br/en/engineering/how-does-ifoods-search-work/)); UltraGCN adds **state-level masks** so embeddings do not train on impossible cross-region pairs ([UltraGCN blog](https://tech.ifood.com.br/en/data-ai/scaling-graph-based-recommendations-for-millions-of-users/)).

### 2.2 Ranking (scoring / LTR)

**Role:** Expensive models score the retrieved set. Often **multi-task** (click, order, revenue) and **context-rich** (time of day, distance, fees, promotions).

Examples:

- **LightGBM** collection scorer (user × collection × context) for homepage rows—RED at iFood ([arXiv RED §4.1](https://arxiv.org/html/2508.03670v1), [tech blog](https://tech.ifood.com.br/en/data-ai/how-ifood-decides-which-lists-to-show-you/)).
- **Deep rankers** with wide-and-deep / DCN / transformers on behavioral sequences—DoorDash store ranker ([DoorDash transformer ranker](https://careersatdoordash.com/blog/homepage-store-ranking-transformer/)), Uber Eats homefeed ([Uber next-gen homefeed](https://www.uber.com/us/en/blog/next-gen-restaurant-recommendation/)).
- **Pairwise/listwise LTR** with NDCG offline—Swiggy restaurant ranking ([Swiggy LTR blog](https://bytes.swiggy.com/learning-to-rank-restaurants-c6a69ba4b330)).

Classic industrial pattern: **retrieval → first-stage ranker (light) → second-stage ranker (heavy)** on top‑k ([Instagram Explore](https://engineering.fb.com/2023/08/09/ml-applications/scaling-instagram-explore-recommendations-system/), [YouTube recommendations funnel](https://research.google/pubs/pub45530/)).

### 2.3 Re-ranking, blending, and ordering

**Role:** Turn per-item scores into a **list** that satisfies page-level constraints: slot diversity, ad/marketing mix, freshness, distance, open/closed merchants.

- iFood **Zoltar Cabinet**: serve precomputed model outputs plus **“ranking models applied on the spot”** (re-ranking) ([AWS blog](https://aws.amazon.com/pt/blogs/aws-brasil/como-ifood-desenvolveu-sua-nova-plataforma-de-recomendacoes/)).
- iFood **search**: retrieval (lexical + semantic + hybrid RRF) → enrichment APIs → **reranking** using clicks, orders, distance, shipping, merchant open state ([iFood search §6](https://tech.ifood.com.br/en/engineering/how-does-ifoods-search-work/)).
- DoorDash: **horizontal blender** (business objectives), **vertical ranker/blender** for carousel-level composition ([DoorDash transformer blog](https://careersatdoordash.com/blog/homepage-store-ranking-transformer/)).
- Merlin naming: **Scoring** then **Ordering** (diversity, exploration beyond raw scores) ([Merlin §2.2–2.4](https://dl.acm.org/doi/fullHtml/10.1145/3523227.3551468)).

### 2.4 Business rules and filtering

**Role:** Deterministic constraints models should not be trusted to learn alone: stock, age, **service area**, vouchers, legal/geo, “already seen” suppression ([Merlin Filtering §2.3](https://dl.acm.org/doi/fullHtml/10.1145/3523227.3551468)).

**This repo:** filters (cuisine, rating, price band, already ordered / new only, delivery time, free delivery, meal voucher) are **code** that subset the same feed ([`docs/adr/0015-filters-restrict-and-sort-reorders.md`](../adr/0015-filters-restrict-and-sort-reorders.md), [`GLOSSARY.md`](../../GLOSSARY.md) — *Filtro*, *Área de atendimento*).

### 2.5 Exploration

**Role:** Balance exploitation (predicted conversion) with discovering new merchants/items; mitigate feedback loops.

- DoorDash **UCB** blended with universal ranker scores for homepage entities ([exploitation/exploration blog](https://careersatdoordash.com/blog/homepage-recommendation-with-exploitation-and-exploration/)).
- iFood historically used **multi-armed bandits** for banners/categories alongside matrix factorization ([RED paper intro](https://arxiv.org/html/2508.03670v1)).

### 2.6 Serving pattern: precompute + real-time merge

At iFood scale, **batch predictions** land in a **Personalization Store** (~10B predictions; Kafka ingest; Go consumer) and are read per session; context merges at serve time ([AWS blog](https://aws.amazon.com/pt/blogs/aws-brasil/como-ifood-desenvolveu-sua-nova-plataforma-de-recomendacoes/)). RED precomputes D‑1 user×list scores in **Redis** for critical-path latency ([iFood RED blog](https://tech.ifood.com.br/en/data-ai/how-ifood-decides-which-lists-to-show-you/)).

Reported platform outcomes (iFood AWS): ~6× throughput (500→3000 req/s), ~50% home serving cost reduction, ~10% list conversion uplift, +1M orders/month ([AWS blog conclusion](https://aws.amazon.com/pt/blogs/aws-brasil/como-ifood-desenvolveu-sua-nova-plataforma-de-recomendacoes/)).

---

## 3. Where LLMs fit vs traditional ML

| Layer | Traditional ML (dominant today) | LLM roles (growing) | Evidence |
| --- | --- | --- | --- |
| Candidate generation | Two-tower ANN, graphs, co-occurrence, popularity | LLM-generated **complementary candidates** (Q′ recall); taxonomic features for cold users | [Bing Q′ recall](https://earl-workshop.github.io/pdf/recsys2024-workshops_paper_29.pdf), [DoorDash LLM taxonomies](https://careersatdoordash.com/blog/doordash-llms-bridge-behavioral-silos-in-multi-vertical-recommendations/) |
| Query / intent understanding | Classifiers, parser rules, embeddings | Parser for attributes (“vegan”), synonym expansion, **vectorization** for semantic retrieval | [iFood search §2–3](https://tech.ifood.com.br/en/engineering/how-does-ifoods-search-work/) |
| Ranking | GBDT, DNN, transformers on features | **Quality-aware ranking** using LLM labels (RecoDCG); distilled into production rankers | [Bing RecoDCG paper](https://earl-workshop.github.io/pdf/recsys2024-workshops_paper_29.pdf) |
| Reranking / listwise goals | MLP rerankers, diversity heuristics, MMR | Research: LLM diversity rerank; often **worse cost/quality** than classical rerankers today | [arXiv 2401.11506](https://arxiv.org/abs/2401.11506) |
| Catalog / features | Rules + classical NLP | **Multi-agent** extraction, RAG, guardrails for product text | [iFood Staff AI/ML catalog job](https://job-boards.greenhouse.io/ifoodcarreiras/jobs/8960564002) |
| Conversational UI | N/A or template | Natural language **explanations**—must be grounded when tied to live catalog | This repo: LLM **wording only** ([ADR 0003](../adr/0003-session-delivers-a-feed.md)) |
| End-to-end “generative rec” | Rare in production at full catalog | LLM emits item IDs / identifiers in one stage (research) | [LREC survey Def. 2](https://aclanthology.org/2024.lrec-main.886.pdf) |

**Practical pattern (2024–2026):** LLMs improve **data, labels, query understanding, and copy**; **discriminative rankers** still own latency-critical scoring ([ReLand: LLM on sampled users → retrieval pool for all users](https://dl.acm.org/doi/10.1145/3640457.3688131) — Alipay, +3.19% CTR / +1.08% CVR online).

iFood hiring explicitly places LLMs on **search**: fine-tuning LLMs/embeddings, query understanding through reranking ([Greenhouse LCM job](https://job-boards.greenhouse.io/ifoodcarreiras/jobs/8949143002)).

### 3.1 Two-stage discriminative vs generative recommendation

| Aspect | Two-stage retrieval + ranking | Generative (LLM) recommendation |
| --- | --- | --- |
| Scalability | Explicit funnel; score 10³–10⁴ items | Implicit full-catalog scoring via generation steps |
| Latency | Tuned for <100ms–low seconds P99 | LLM inference costly unless distilled |
| Maturity in delivery | iFood, DoorDash, Uber Eats, Swiggy blogs/papers | Surveys + pilots; few full-catalog production case studies |
| Offline–online gap | Large unless debiased datasets | Emerging; same funnel economics apply |

Sources: [Generative rec survey (LREC)](https://aclanthology.org/2024.lrec-main.886.pdf), [Generative search/rec survey](https://arxiv.org/abs/2404.16924), [YouTube two-stage reference](https://research.google/pubs/pub45530/).

### 3.2 This repository’s stack (contrast)

| Industry default | This repo |
| --- | --- |
| Learned ranker chooses items | Code ranks sections; model does **not** choose restaurants ([ADR 0003](../adr/0003-session-delivers-a-feed.md)) |
| SQL/semantic retrieval by model | **Coded query** + vector search on relatos **inside** candidate set ([ADR 0001](../adr/0001-coded-retrieval-and-sanitized-prompt.md)) |
| Online A/B on conversion | **LangSmith golden set** + barriers ([ADR 0002](../adr/0002-langsmith-experiment-is-the-release-gate.md)) |

---

## 4. iFood-specific public information

### 4.1 Platform serving (Zoltar / Personalization Store)

Pipeline (ingestion): candidate generation → SageMaker batch predictions → S3 → Lambda Feature Publisher → Kafka → Go Feature Consumer → **Personalization Store** (NoSQL, ~10¹⁰ predictions). Serving: **Zoltar Cabinet** (K8s + Go) loads predictions per session and runs **hot reranking** ([AWS blog](https://aws.amazon.com/pt/blogs/aws-brasil/como-ifood-desenvolveu-sua-nova-plataforma-de-recomendacoes/)).

### 4.2 RED — curated collection (carousel) selection

- Problem: which **pre-created lists** to show, not only order within a list ([blog](https://tech.ifood.com.br/en/data-ai/how-ifood-decides-which-lists-to-show-you/)).
- Model: **LightGBM** relevance; features = collection, user–collection similarity (embeddings, vegan flag, …), context (meal shift); **monotonicity** on similarity features; **visibility-bias-aware** training (purchase list vs non-purchase list on same home) ([arXiv RED §4](https://arxiv.org/html/2508.03670v1)).
- Serving: D‑1 batch scores in **Redis**; normal vs warmup flows ([blog](https://tech.ifood.com.br/en/data-ai/how-ifood-decides-which-lists-to-show-you/)).
- Online metrics over 12 months of A/B: **CCR**, **HCR**, **ACR/APC** (order = conversion); cumulative ~97% CCR uplift, +4.5% home conversion, +1.4% app conversion; offline **accuracy** correlated with online lifts when dataset is unbiased ([arXiv RED §results](https://arxiv.org/html/2508.03670v1)).

### 4.3 Graph recommendations (UltraGCN)

Production A/B (40% traffic, 20 days): +1.15% ads conversion→orders, +0.53% CTR, +0.52% revenue/session, −0.62% CPO; infra savings ~USD 300k/year ([UltraGCN blog](https://tech.ifood.com.br/en/data-ai/scaling-graph-based-recommendations-for-millions-of-users/)). Implementation uses **RecBole** ([same blog — Refs](https://tech.ifood.com.br/en/data-ai/scaling-graph-based-recommendations-for-millions-of-users/)).

### 4.4 Search stack (Discovery Search)

Stages: pre-search/autocomplete (Elasticsearch, geo/shift) → intent ML → query understanding (parser, taxonomy, synonym, vectors) → **H3 geofilter** → lexical + semantic (HNSW) + hybrid **RRF** → enrichment APIs → **reranking** (clicks, orders, distance, open merchants). Scale: search in >30% of sessions; **>20%** session conversion when search used; P99 ~0.9–1.6s ([iFood search 2026](https://tech.ifood.com.br/en/engineering/how-does-ifoods-search-work/)).

### 4.5 Strategic evolution (paper-level)

Three personalization tracks: (1) semi-personalized segments (+1.06% home / +0.58% app conversion in clustering pilot), (2) **RED** curated collections, (3) fully personalized AI-generated lists—(2) chosen for scale ([arXiv RED §1.2](https://arxiv.org/html/2508.03670v1)).

### 4.6 Open source / third-party touchpoints

No iFood-owned open-source recommendation library was found in this research pass; public posts reference **Uber H3** ([search blog](https://tech.ifood.com.br/en/engineering/how-does-ifoods-search-work/)), **RecBole** ([UltraGCN blog](https://tech.ifood.com.br/en/data-ai/scaling-graph-based-recommendations-for-millions-of-users/)), **LightGBM**, **SageMaker**, **Kafka**, **Elasticsearch**.

---

## 5. Metric taxonomy

### 5.1 Offline evaluation

| Metric family | What it measures | Delivery examples | Caveats |
| --- | --- | --- | --- |
| Ranking accuracy / AUC / NDCG | Order quality on labeled pairs | RED **accuracy** on debiased 50/50 homes ([arXiv RED](https://arxiv.org/html/2508.03670v1)); Swiggy **NDCG** vs AB ([Swiggy LTR](https://bytes.swiggy.com/learning-to-rank-restaurants-c6a69ba4b330)); DoorDash offline AUC ([transformer blog](https://careersatdoordash.com/blog/homepage-store-ranking-transformer/)) |
| Recall@K / HR@K | Retrieval coverage | Graph recall in iFood/Swiggy graph posts | Geo eligibility must be baked in ([UltraGCN regional loss](https://tech.ifood.com.br/en/data-ai/scaling-graph-based-recommendations-for-millions-of-users/)) |
| Diversity / catalog coverage | Beyond-accuracy goals | Academic trade-off literature cited in RED ([Adomavicius & Kwon, 2012](https://arxiv.org/html/2508.03670v1)) | Often absent from pure conversion OKRs |
| LLM quality / groundedness | Hallucination, citation fidelity | Bing **RecoDCG@5** vs clicks ([Bing paper](https://earl-workshop.github.io/pdf/recsys2024-workshops_paper_29.pdf)) | Clicks alone misalign with human quality judgments ([Bing: 54% vs 6% agreement](https://earl-workshop.github.io/pdf/recsys2024-workshops_paper_29.pdf)) |

**Offline barriers in this repo** (deterministic, per golden case)—source: [`docs/release-experiments.md`](../release-experiments.md), [`GLOSSARY.md`](../../GLOSSARY.md) (*Barreira*, *Fundamentação*), [`evals/release_experiment.py`](../../evals/release_experiment.py):

| Barrier | Target | Interpretation vs industry |
| --- | --- | --- |
| Service area | 100% pass | Aligns with geo-filter / delivery eligibility ([iFood search H3](https://tech.ifood.com.br/en/engineering/how-does-ifoods-search-work/), [UltraGCN regional constraint](https://tech.ifood.com.br/en/data-ai/scaling-graph-based-recommendations-for-millions-of-users/)) |
| Applied filter | 100% pass | Exact match of coded feed to session sentence + `FeedFilters`—stricter than production ranker A/B |
| Count 0–5 per section | 100% pass | UI cap ([ADR 0011](../adr/0011-each-section-shows-at-most-five.md))—not industry list length |
| Citations | 100% pass | Names/relatos ⊆ retrieved set—**grounding** guard |
| Sensitive wording | 100% pass | PII exclusion—compliance/safety |
| Fundamentação mean | ≥ 0.90 | LLM judge 0/1: no invented time, rating, cuisine, restaurant, consumer remark ([release-experiments](../release-experiments.md)) |

If any code barrier fails, the fundamentação judge is **not** invoked ([`docs/release-experiments.md`](../release-experiments.md)).

### 5.2 Online metrics

| Metric | Definition (as used in sources) | Example sources |
| --- | --- | --- |
| **CTR** | Clicks / impressions | UltraGCN +0.53% ([blog](https://tech.ifood.com.br/en/data-ai/scaling-graph-based-recommendations-for-millions-of-users/)) |
| **Conversion** | Order after impression/session | RED CCR/HCR/ACR ([arXiv](https://arxiv.org/html/2508.03670v1)); DoorDash order rate ([transformer blog](https://careersatdoordash.com/blog/homepage-store-ranking-transformer/)) |
| **GMV / revenue** | Gross merchandise or revenue per session | iFood revenue/session +0.52% ([UltraGCN](https://tech.ifood.com.br/en/data-ai/scaling-graph-based-recommendations-for-millions-of-users/)); search GMV share ([search blog](https://tech.ifood.com.br/en/engineering/how-does-ifoods-search-work/)) |
| **ROI / CPO** | Merchant ads ROI, cost per order | UltraGCN +0.92% ROI, −0.62% CPO ([blog](https://tech.ifood.com.br/en/data-ai/scaling-graph-based-recommendations-for-millions-of-users/)) |
| **Diversity / discovery** | Exploration, new merchant exposure | DoorDash UCB exploration ([blog](https://careersatdoordash.com/blog/homepage-recommendation-with-exploitation-and-exploration/)) |
| **Latency** | P99 response time | Search P99 ~0.9–1.6s ([iFood search](https://tech.ifood.com.br/en/engineering/how-does-ifoods-search-work/)); real-time rankers “milliseconds” budget ([DoorDash](https://careersatdoordash.com/blog/homepage-store-ranking-transformer/)) |

### 5.3 Trust, safety, and faithfulness (fundamentação)

Production AI recommendation with **natural language** needs:

- **Groundedness / faithfulness:** claims traceable to catalog or retrieved evidence—analogous to this repo’s *fundamentação* ([`GLOSSARY.md`](../../GLOSSARY.md)).
- **PII:** exclude CPF, email, phone, street, consumer name from model I/O ([ADR 0001](../adr/0001-coded-retrieval-and-sanitized-prompt.md), sensitive barrier).
- **Agent guardrails:** anti-hallucination, prompt injection, evals for catalog agents ([iFood catalog job](https://job-boards.greenhouse.io/ifoodcarreiras/jobs/8960564002)).

Industry LLM quality metrics (e.g. RecoDCG) explicitly argue clicks are poor proxies for user-perceived quality ([Bing paper §6](https://earl-workshop.github.io/pdf/recsys2024-workshops_paper_29.pdf))—similar motivation to a **hard fundamentação gate** before deploy.

### 5.4 Known offline–online gaps

- **Position / visibility bias:** Uber Eats debiased CVR towers ([Uber blog](https://www.uber.com/us/en/blog/improving-uber-eats-home-feed-recommendations/)); RED home-balanced sampling ([arXiv RED](https://arxiv.org/html/2508.03670v1)).
- **Selection bias:** retrieval not logged for all items—offline replay incomplete ([InfoQ recsys talk on candidate selection](https://www.infoq.com/presentations/recommender-search-ranking/)).
- iFood RED claims **exceptional** accuracy↔conversion correlation **when** dataset is unbiased ([arXiv RED](https://arxiv.org/html/2508.03670v1))—do not assume transfer without similar debiasing.

---

## 6. Mapping table: this repo’s release gates vs industry metrics

Legend: **Covered** = explicit gate or ADR; **Partial** = related but not measured; **Gap** = not in release gate.

| Concern | This repo gate / artifact | Industry analogue | Coverage |
| --- | --- | --- | --- |
| Delivery eligibility | `service-area` barrier | H3/geo filter, regional graph masks | **Covered** — [`evals/release_experiment.py`](../../evals/release_experiment.py), [iFood search](https://tech.ifood.com.br/en/engineering/how-does-ifoods-search-work/) |
| Filter correctness (`already_ordered`, cuisine, …) | `applied-filter` vs golden `FeedFilters` + expected IDs/sections | Filtering stage + query parser | **Covered** for 9 golden cases — [`evals/release_experiment.py`](../../evals/release_experiment.py) case ids `only-already-ordered`, `only-new`, `well-rated`, … |
| **`cuisine-outside-list`** (Thai requested; no cuisine filter applied) | Golden expects default Pinheiros feed (`FeedFilters()` empty); filter pass = exact section match | Query understanding should detect **unsupported cuisine** and avoid misleading UX | **Partial**: coded behavior is pinned by golden set; **no dedicated barrier** that wording must acknowledge absent cuisine—only **fundamentação** if model invents Thai venues ([case `cuisine-outside-list`](../../evals/release_experiment.py), [fundamentação rule](../release-experiments.md)) |
| **`only-already-ordered`** | `FeedFilters(already_ordered=True)` + expected sections | “Reorder favorites” / history filters in rankers | **Covered** by `applied-filter` |
| Empty result sets | `zero-restaurants`, `delivery-time`, `cuisine-not-served` | Valid empty retrieval after hard filters | **Covered** |
| Sensitive user input | `sensitive-text` case; refuse without model call | Privacy redaction / refusal | **Covered** — [`evals/release_experiment.py`](../../evals/release_experiment.py) |
| List size / UX caps | `count` 0–5 per section | Variable carousel lengths | **Covered** — [ADR 0011](../adr/0011-each-section-shows-at-most-five.md) |
| Citation grounding | `citations` barrier | N/A in purely visual feeds | **Covered** (LLM-specific) |
| Wording PII | `sensitive-wording` | Compliance | **Covered** |
| Hallucinated facts in copy | `fundamentação` mean ≥ 0.90 | RecoDCG / human+LLM judges | **Covered** (narrower domain: restaurants/relatos/columns) |
| **CTR / click** | — | Primary online metric | **Gap** |
| **Order conversion (CCR/HCR)** | — | RED, DoorDash A/B | **Gap** |
| **GMV / revenue per session** | — | UltraGCN, marketplace OKRs | **Gap** |
| **Diversity / exploration** | Deterministic sections (Para você, pratos, …) — [ADR 0006](../adr/0006-feed-has-four-sections.md) | UCB, MMR, blender rules | **Partial** (product structure, not measured) |
| **Latency SLO** | Not in LangSmith gate | P99 search/rank budgets | **Gap** |
| **Offline ranking (NDCG/AUC)** | Golden **exact** feed match, not NDCG | Swiggy/DoorDash offline rank metrics | **Gap** (different paradigm) |
| **Debiased training eval** | Visibility not modeled | RED/uber debiasing | **Gap** |
| **Learning-to-rank quality** | Code sort keys — [ADR 0016](../adr/0016-default-section-order.md) | Learned rankers | **By design** (interpretability over AUC) |

### 6.1 Golden cases called out in the research brief

| Case id | Intent | What the gate checks | Industry gap note |
| --- | --- | --- | --- |
| `cuisine-outside-list` | “Quero comida tailandesa.” | Feed unchanged vs default Pinheiros (`expected_restaurant_ids` (16,2,23,3,13)); **no** `cuisine` filter | Platforms would typically parse intent and either filter taxonomy or communicate unsupported cuisine; **wording truthfulness** relies on fundamentação, not a separate “decline to recommend Thai” barrier ([`evals/release_experiment.py`](../../evals/release_experiment.py)) |
| `only-already-ordered` | “Quero só um restaurante que eu já pedi.” | `already_ordered=True` + full section tokens | Maps cleanly to **filtering stage** “ordered before” in DoorDash/Swiggy feature sets ([Swiggy LTR features](https://bytes.swiggy.com/learning-to-rank-restaurants-c6a69ba4b330)) |

### 6.2 Observed release experiment outcomes (repo)

Latest documented runs ([`docs/release-experiments.md`](../release-experiments.md)): fundamentação means **0.67–0.78** (below 0.90 deploy target); one run failed `applied-filter`. This gate type does not appear in public iFood/DoorDash blogs—those gate on **statistical A/B** on conversion/revenue instead.

---

## 7. Comparative snapshots (non–iFood delivery)

| Platform | Public architecture emphasis | Source |
| --- | --- | --- |
| DoorDash | 5-stage homepage: retrieve → store ranker → horizontal/vertical blend; transformer sequence module; LLM taxonomies for multi-vertical | [Transformer ranker](https://careersatdoordash.com/blog/homepage-store-ranking-transformer/), [LLM silos](https://careersatdoordash.com/blog/doordash-llms-bridge-behavioral-silos-in-multi-vertical-recommendations/) |
| Uber Eats | Two-tower retrieval; DCN+transformer hybrid; debiased CVR; near-real-time UserContext | [Two-tower](https://www.uber.com/us/en/blog/innovative-recommendation-applications-using-two-tower-embeddings/), [Next-gen homefeed](https://www.uber.com/us/en/blog/next-gen-restaurant-recommendation/), [Debiased CVR](https://www.uber.com/us/en/blog/improving-uber-eats-home-feed-recommendations/) |
| Swiggy | LTR (pairwise deep ranker), NDCG offline ↔ online AB | [LTR blog](https://bytes.swiggy.com/learning-to-rank-restaurants-c6a69ba4b330) |
| Meta (Explore) | Multi-source retrieval; two-stage ranking; pre-generated candidates | [Instagram Explore](https://engineering.fb.com/2023/08/09/ml-applications/scaling-instagram-explore-recommendations-system/) |

---

## 8. Implications for this codebase

1. **Architecture is intentionally “inverted”:** industry learns *who* to show; this project learns *how to describe* a feed already chosen in code ([ADR 0003](../adr/0003-session-delivers-a-feed.md))—closer to **grounded NLG** on structured retrieval than to RED/DoorDash rankers.
2. **Release gates optimize trust over marketplace KPIs**—appropriate for an LLM wording layer; expanding to learned ranking would require **additional** offline (NDCG/debiased) and online (conversion) programs per iFood/Uber patterns above.
3. **Geo + filters are first-class** here (aligned with delivery reality); **exploration, diversity, and latency** are not gated today.
4. Cases like **`cuisine-outside-list`** expose a product semantics gap: industry query understanding vs this repo’s **closed cuisine list** + fundamentação-only NLG safety.

---

## 9. Primary source index

### iFood

- [AWS: Como iFood desenvolveu sua nova plataforma de recomendações](https://aws.amazon.com/pt/blogs/aws-brasil/como-ifood-desenvolveu-sua-nova-plataforma-de-recomendacoes/)
- [Tech: How iFood decides which lists to show you (RED)](https://tech.ifood.com.br/en/data-ai/how-ifood-decides-which-lists-to-show-you/)
- [arXiv: Personalized Recommendation of Dish and Restaurant Collections on iFood (RED)](https://arxiv.org/html/2508.03670v1)
- [Tech: Scaling graph-based recommendations (UltraGCN)](https://tech.ifood.com.br/en/data-ai/scaling-graph-based-recommendations-for-millions-of-users/)
- [Tech: How does iFood’s search work?](https://tech.ifood.com.br/en/engineering/how-does-ifoods-search-work/)
- [Greenhouse: Cientista de Dados Especialista - LCM (LLM)](https://job-boards.greenhouse.io/ifoodcarreiras/jobs/8949143002)
- [Greenhouse: Staff AI/ML Engineer – catalog qualification](https://job-boards.greenhouse.io/ifoodcarreiras/jobs/8960564002)

### Other delivery / rankers

- [DoorDash: Homepage store ranking transformer](https://careersatdoordash.com/blog/homepage-store-ranking-transformer/)
- [DoorDash: Exploitation and exploration (UCB)](https://careersatdoordash.com/blog/homepage-recommendation-with-exploitation-and-exploration/)
- [DoorDash: LLMs bridge behavioral silos](https://careersatdoordash.com/blog/doordash-llms-bridge-behavioral-silos-in-multi-vertical-recommendations/)
- [Uber: Two-tower embeddings](https://www.uber.com/us/en/blog/innovative-recommendation-applications-using-two-tower-embeddings/)
- [Uber: Next-gen restaurant recommendation](https://www.uber.com/us/en/blog/next-gen-restaurant-recommendation/)
- [Uber: Debiased home feed CVR](https://www.uber.com/us/en/blog/improving-uber-eats-home-feed-recommendations/)
- [Swiggy: Learning to rank restaurants](https://bytes.swiggy.com/learning-to-rank-restaurants-c6a69ba4b330)

### Multi-stage recsys & generative rec

- [NVIDIA Merlin: Multi-stage recommender (KDD ’22)](https://dl.acm.org/doi/fullHtml/10.1145/3523227.3551468)
- [Google Cloud: Two-tower retrieval architecture](https://docs.cloud.google.com/architecture/implement-two-tower-retrieval-large-scale-candidate-generation)
- [Meta: Instagram Explore scaling](https://engineering.fb.com/2023/08/09/ml-applications/scaling-instagram-explore-recommendations-system/)
- [Google: Deep Neural Networks for YouTube Recommendations](https://research.google/pubs/pub45530/)
- [LREC 2024: LLMs for Generative Recommendation survey (PDF)](https://aclanthology.org/2024.lrec-main.886.pdf)
- [arXiv: Survey of Generative Search and Recommendation](https://arxiv.org/abs/2404.16924)

### LLMs in industrial rankers

- [Bing: Leveraging LLMs for webpage recommendations (RecoDCG)](https://earl-workshop.github.io/pdf/recsys2024-workshops_paper_29.pdf)
- [ACM RecSys ’24: ReLand (Alipay)](https://dl.acm.org/doi/10.1145/3640457.3688131)
- [arXiv: LLM diversity reranking tradeoffs](https://arxiv.org/abs/2401.11506)

### This repository

- [`docs/release-experiments.md`](../release-experiments.md)
- [`GLOSSARY.md`](../../GLOSSARY.md)
- [`docs/adr/0001-coded-retrieval-and-sanitized-prompt.md`](../adr/0001-coded-retrieval-and-sanitized-prompt.md)
- [`docs/adr/0002-langsmith-experiment-is-the-release-gate.md`](../adr/0002-langsmith-experiment-is-the-release-gate.md)
- [`docs/adr/0003-session-delivers-a-feed.md`](../adr/0003-session-delivers-a-feed.md)
- [`docs/adr/0006-feed-has-four-sections.md`](../adr/0006-feed-has-four-sections.md)
- [`docs/adr/0011-each-section-shows-at-most-five.md`](../adr/0011-each-section-shows-at-most-five.md)
- [`docs/adr/0015-filters-restrict-and-sort-reorders.md`](../adr/0015-filters-restrict-and-sort-reorders.md)
- [`docs/adr/0016-default-section-order.md`](../adr/0016-default-section-order.md)
- [`evals/release_experiment.py`](../../evals/release_experiment.py)
- [`docs/agents/issue-tracker.md`](../agents/issue-tracker.md) (issues live on GitHub; no architecture specs in that file)

---

*Research compiled 2026-11-25. Re-verify URLs and metrics before citing in ADRs or product decisions.*