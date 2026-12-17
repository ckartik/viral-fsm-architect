---
name: viral-fsm-architect
description: >
  Model, simulate, and optimize consumer-product virality as an Absorbing Markov Chain (FSM)
  coupled to a quota-censored, heavy-tailed branching process. Audits a codebase to map every
  user-journey state and absorbing leak, calibrates high-variance Bayesian Beta posteriors from
  small pilots or anonymized messaging logs, runs Monte Carlo simulations to find unbounded
  dynamic quota policies, ranks architectural code changes by R0 elasticity, and publishes the
  full report to Notion. Use when optimizing viral loops, K-factor/R0, referral/invite quotas,
  or recipient-to-sender conversion.
---

# Viral FSM Architect

Turn any referral, invite, or recipient-to-sender product flow into a rigorous **Absorbing Markov Chain + Heavy-Tailed Branching Process**, identify the exact code-level leaks suppressing $R_0$, simulate dynamic quota policies, and publish the results directly to **Notion**.

## KSSTO Blueprint (`Notion Hack: Build Your GTM Hub` — Track: Attract & Convert)

| Dimension | Specification |
| --- | --- |
| **Knowledge** | Target codebase (routes, auth gates, invite/share endpoints, quota logic), optional pilot counts ($k/n$), and optional anonymized messaging stats (`references/message_mining_schema.json`). |
| **State** | Absorbing Markov Chain state table ($S_0 \dots S_k$ transient, $A_1 \dots A_m$ leaks), Power-Prior Bayesian Beta posteriors ($\lambda \in [0.25, 0.5]$), and simulation snapshots (`/tmp/virality_report.json`). |
| **Skill** | `viral-fsm-architect` — audits code-level leaks, runs zero-dependency Monte Carlo & quota-censoring simulations (`scripts/simulate_virality.py`), ranks edits by $\partial R_0 / \partial \theta$, and formats a Notion report (`scripts/post_to_notion.py`). |
| **Trigger** | Explicit on-demand user invocation when auditing a viral loop, diagnosing $R_0 < 1$, or tuning invite quotas (**zero autonomous outreach** or background firing). |
| **Output** | **Human-in-the-loop** Notion GTM Hub page (KPI callout, Mermaid FSM diagram, P10/P50/P90 regime table, ranked Action Roadmap) published as a draft for human review before any code or quota change ships. |

## Guardrails & Verification Tests (`05 · Test your skill`)

- **Ask Instead of Guessing:** If required funnel telemetry, pilot counts ($k/n$), quota limits, or anonymized messaging logs are missing, **STOP and ask the user** for the missing fact instead of fabricating a point K-factor. If the user asks for a prior-only run, explicitly label every assumption and preserve wide Beta credible intervals (`P10–P90`).
- **Privacy & Anonymization:** Never ingest, store, or publish raw private message bodies or PII (names, handles, emails, phone numbers). Require hashed contact IDs and aggregate counts matching `references/message_mining_schema.json`.
- **Human-in-the-Loop Output:** Always publish to Notion as a reviewed draft / Action Roadmap for human sign-off. Never send outbound messages, trigger invites, or mutate production quotas autonomously.
- **Dry-Run Verification Test:** Validate the pipeline locally without touching a live Notion workspace:
  ```bash
  python3 scripts/simulate_virality.py --seeds 250 --trials 1000 --output /tmp/test_report.json
  python3 scripts/post_to_notion.py --input /tmp/test_report.json --dry-run
  ```

## Workflow

### Step 1: Map the Codebase to an Absorbing Markov Chain (FSM)
Inspect the target repository's routes, auth gates, sharing/invite endpoints, and quota/billing logic. Map every step of a single outbound share/invite to:
- **Transient states ($S_0 \dots S_k$):** Created $\to$ Delivered (by channel: IG DM, WhatsApp, iMessage, Link) $\to$ Landed $\to$ Engaged $\to$ Emotional/Value Peak $\to$ In-App Response $\to$ Account/Guest Activation $\to$ Outbound Composer $\to$ Active Giver.
- **Absorbing leak states ($A_1 \dots A_m$):** Unsent drafts, unopened threads/message requests, pre-peak drops, silent consumption, **off-platform reciprocity leaks** (e.g., replying in IG DM/WhatsApp instead of in-app), WebView/auth walls, replied-only churn, zero-send accounts, and **quota-capped super-connectors**.

### Step 2: Calibrate Bayesian Priors (Never Overfit Small Pilots)
- Factorize the peak reciprocity fork into **underlying human reciprocity** ($\rho_{\text{human}}$) $\times$ **in-app capture ratio** ($\gamma_{\text{app}}$).
- When updating from small or un-spec'd pilot observations ($k$ successes in $n$ trials), apply a **Power-Prior Regime Discount** ($\lambda \in [0.25, 0.5]$) so posteriors preserve realistic epistemic variance:
  $$\text{Beta}(\alpha_0 + \lambda k,\; \beta_0 + \lambda (n - k))$$
- If anonymized messaging history (Instagram DMs, WhatsApp, SMS) is available, ingest it using the schema in `references/message_mining_schema.json` to calibrate $\rho_{\text{human}}$, cycle latency, and super-connector seed ranking.

### Step 3: Run the Monte Carlo & Quota-Censoring Simulation
Run the bundled zero-dependency Python simulator:

```bash
python3 scripts/simulate_virality.py \
  --seeds 250 \
  --trials 10000 \
  --output /tmp/virality_report.json
```

Evaluate:
1. **Static vs. Dynamic Quota Right-Censoring:** Compare static free allowances ($F = 3, 5, 10, 25$) against **Dynamic Proof-of-Care Replenishment** ($F_0 = 6$, $+1$ on verified open, $+2$ on reply) to unbind heavy-tailed connectors without exposing dead-link abuse cost.
2. **Regime Comparison:** Compare `Regime 0` (Current Codebase), `Regime 1` (Channel/Auth Friction Removal), and `Regime 2` (Full Viral Graph + Dynamic Quota + Reactivation) across `P10 / P50 / P90` credible intervals for $c$, $\mathbb{E}[N]$, $R_0$, $\mathbb{P}(R_0 > 1)$, and 2-wave total volume.

### Step 4: Rank Architectural Interventions by $\partial R_0 / \partial \theta$
Propose concrete code edits tied to exact file paths and line numbers, ordered by marginal lift in $R_0$:
1. Plugging off-platform reciprocity leaks (e.g., hybrid voice/text reply inside in-app WebViews).
2. Removing premature auth/passkey walls before the first outbound share.
3. Shifting single-item composers to multi-recipient queues (e.g., "Pick 3 people") to lift $\mathbb{E}[D]$.
4. Replacing static caps with dynamic open/reply-triggered replenishment.
5. Adding a lightweight reactivation channel (Web Push / optional contact) for multi-wave impulses.

### Step 5: Publish Results to Notion
Post the structured simulation report, KPI callout, Mermaid FSM diagram, regime comparison table, and ranked engineering plan directly to Notion:

- **Option A — Bundled Notion API Script (works anywhere, zero dependencies):**
  Set `NOTION_API_KEY` (a Notion Internal Integration Token) and `NOTION_PARENT_PAGE_ID` (or `NOTION_DATABASE_ID`), then run:
  ```bash
  python3 scripts/post_to_notion.py \
    --input /tmp/virality_report.json \
    --title "Quill Virality FSM & Bayesian Simulation" \
    --parent-page-id "$NOTION_PARENT_PAGE_ID"
  ```
- **Option B — Notion MCP Server (if connected in Claude):**
  If a Notion MCP server is available, read `/tmp/virality_report.json` and call the Notion MCP page-creation tool with the formatted Markdown/blocks directly.

## Bundled Resources
- `scripts/simulate_virality.py` — Zero-dependency Python 3.10+ Absorbing Markov Chain, heavy-tailed quota-censoring, and Bayesian Monte Carlo engine (outputs JSON + Markdown).
- `scripts/post_to_notion.py` — Zero-dependency Python 3.10+ Notion API publisher (creates rich pages with callouts, tables, Mermaid code blocks, and action checklists).
- `references/message_mining_schema.json` — Anonymized contact-level JSON schema for calibrating priors from historic Instagram/WhatsApp/SMS threads.
