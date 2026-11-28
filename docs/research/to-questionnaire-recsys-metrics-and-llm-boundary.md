# Discovery questionnaire — recommendation metrics, LLM boundary, and release practice

**Purpose:** Gather decisions and facts the project owner cannot infer alone: where an LLM belongs in a delivery-style recommender, which metrics deserve release weight, whether the current LangSmith gate is production-realistic, how to handle two failing golden cases, roadmap between coded feed vs learned ranker, and how strong teams run eval and experiments.

**From:** Otniel (owner, `restaurant-recommendation-system`)  
**To:** _[Preencher: nome, papel, e onde atuou — ex. recsys/ML em delivery em escala]_  
**How your answers will be used:** Inputs for ADRs, metric tiering, issue #41 closure criteria, and optional updates to `docs/research/recommendation-architecture-and-metrics.md` — not shared externally without your consent.

## Context

This project is a restaurant recommendation API for a demo/production gate, not a full marketplace. **Retrieval, filters, section order, and feed shape are code** (ADRs 0001, 0003, 0015). An LLM may write card copy and runs in **release eval** (filter completion + fundamentação judge); production API often uses **deterministic wording** instead. Deploy is blocked until a manual LangSmith experiment on the **same commit** passes: five **code barriers** (100% each) on nine golden cases, then **fundamentação** mean ≥ 0.90 (per-case 0/1: no invented delivery time, rating, cuisine, restaurant, or consumer remark). Latest logged runs pass barriers but fundamentação is ~0.67–0.78; cases `cuisine-outside-list` and `only-already-ordered` still score 0 on the judge. Public iFood/DoorDash stacks use multi-stage retrieval + learned rankers + A/B on conversion; this repo intentionally inverts that for trust on NLG. The recipient’s job is to close the gap between “what we gate today” and “what we should gate for an AI-engineering architecture inspired by delivery leaders.”

## How to answer

**When:** Async is fine; aim for ~30–45 minutes.  
**Format:** Reply under each `>` block (bullets or short prose).  
**Uncertainty:** Write “unsure” and why — that is useful. Partial answers are welcome.  
**Confidentiality:** No need for internal numbers from your employer; patterns and trade-offs are enough.

---

## LLM boundary in the stack

### In a delivery platform at scale, which user-facing decisions must never be delegated to an LLM alone?

_Why this matters: it defines the hard ceiling for our “coded retrieval + optional LLM wording” design._

>

### Where have you seen LLMs add the most ROI without owning the final item list (top 3 roles)?

_Why this matters: we need a ordered shortlist of LLM touchpoints (query understanding, copy, labels, etc.)._

>

### For **filter extraction from natural language** (cuisine, already-ordered-only, rating), would you ship an LLM in the hot path, a hybrid (LLM + schema validation + code fallback), or code/rules only? Under what scale or error cost?

_Why this matters: our filter LLM runs in eval but is not wired on `api/main.py`._

>

### When the catalog has **no item for the stated intent** (e.g. “Thai food” with no Thai restaurants), what should the system optimize: unchanged feed + honest copy, explicit empty state, or query-time redirect? What do production teams usually do?

_Why this matters: golden case `cuisine-outside-list` keeps the default feed; risk is misleading wording._

>

## Metrics — priority and weight

### If you had to rank **six metric families** for a **first production LLM layer on top of a coded feed**, from “must gate release” to “nice in dashboard only,” what order would you use?

Families to consider: (1) geo/service area, (2) filter correctness vs session intent, (3) grounding/fundamentação in copy, (4) PII/safety in text, (5) offline ranking quality (NDCG/AUC), (6) online CTR/conversion/GMV.

_Why this matters: we must not pretend CTR matters equally before we have traffic._

>

### Should **fundamentação / faithfulness** be a **hard deploy gate** (like our 0.90 mean), a **canary gate**, or **monitoring only**? What threshold or process have you seen work?

>

### What **online** metrics would you add **only after** learned ranking or meaningful traffic — and which would you add **even with zero traffic** (e.g. latency, cost per session)?

>

### How do teams avoid optimizing **clicks** when the product goal is **trustful copy** (analogous to RecoDCG vs CTR)? One concrete practice you recommend.

>

## Release gate (barriers + LangSmith experiment)

### Is a **two-stage gate** (100% deterministic barriers, then LLM judge only if barriers pass) something you would reuse in production? What would you change in our five barriers?

Barriers today: service area, applied filter, count 0–5 per section, citations ⊆ retrieval, sensitive wording free of PII/consumer name.

>

### Should **nine golden cases** be enough for a **ship/no-ship** decision on wording, or what minimum size / refresh cadence would you require?

>

### One experiment row per commit in `docs/release-experiments.md` — is that sufficient audit trail? What else would you log (dataset version, prompt hash, model id)?

>

## Issue #41 — failing golden cases

### For **“only restaurants I already ordered”** (`only-already-ordered`): when the **feed is correct** but **wording fails** fundamentação, is the fix usually **prompt/facts packaging**, **deterministic templates**, or **judge calibration**? How do you tell them apart?

>

### For **unsupported cuisine** (`cuisine-outside-list`): should we add a **code barrier** (“must not imply availability of requested cuisine”) or rely on the LLM judge only? What would you ship?

>

### Have you seen **judge flakiness** (same facts, different 0/1) on release gates? How is that handled (multi-sample, frozen judge version, human adjudication)?

_Why this matters: we observed possible flakiness on `cuisine-outside-list` in isolation re-runs._

>

## Roadmap — coded feed vs learned ranker

### At what product milestone would you **introduce a learned ranker** instead of extending coded sections? What signals/data minimum would you require?

>

### If the roadmap stays **“code chooses restaurants, LLM only describes”** for 12+ months, which **industry metrics stay permanently out of scope** for release, and which should we still instrument?

>

### Exploration/diversity (new restaurants for the consumer): gate in eval, online A/B only, or explicit product rule in code first?

>

## How teams run eval, A/B, and tooling

### Typical **offline → staging → production** path for a recommender change that touches **natural language** — sketch the steps and owners (ML, backend, product, legal).

>

### How do teams like yours use **LangSmith or similar** vs **custom golden sets** vs **shadow traffic**? What belongs in LangSmith vs git?

>

### For a small team (one primary builder), what is the **minimum viable experiment program** that does not copy iFood’s A/B overhead?

>

## Anything else?

### What did we fail to ask that would change where the LLM sits or which metrics gate release?

>

### May we cite your answers anonymously in an internal ADR? (yes / no / only aggregated)

>