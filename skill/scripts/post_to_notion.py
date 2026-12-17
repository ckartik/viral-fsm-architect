#!/usr/bin/env python3
"""
Zero-dependency Notion publisher for viral-fsm-architect reports.
Creates a formatted Notion page (under a parent page or database) with KPI callouts,
regime comparison table, Mermaid FSM diagram, and ranked engineering interventions.

Environment variables:
  NOTION_API_KEY          Notion Internal Integration Secret (starts with ntn_ or secret_)
  NOTION_PARENT_PAGE_ID   Default parent page UUID (optional if --parent-page-id or --database-id passed)
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

NOTION_VERSION = "2022-06-28"

FSM_MERMAID = """flowchart TD
  S0[Created] -->|p_deliver| S1[Delivered in IG/WA/SMS]
  S0 -->|drop| A1[ABSORB: Unsent Draft]
  S1 -->|p_open| S3[Seal Broken & Listening]
  S1 -->|buried| A2[ABSORB: Unopened]
  S3 -->|p_listen| S4[Emotional Peak]
  S4 -->|rho*(1-gamma)| A5[ABSORB: Off-Platform IG/WA Reply]
  S4 -->|rho*gamma| S6[In-App Reply]
  S6 -->|bridge| S8[Trio Outbound Composer]
  S8 -->|dynamic quota| S9[Active Giver -> Cascades]"""


def rt(text, bold=False, code=False):
    return {
        "type": "text",
        "text": {"content": str(text)[:1950]},
        "annotations": {"bold": bold, "code": code},
    }


def heading(level, text):
    key = f"heading_{level}"
    return {"object": "block", "type": key, key: {"rich_text": [rt(text)]}}


def paragraph(text):
    return {"object": "block", "type": "paragraph", "paragraph": {"rich_text": [rt(text)]}}


def callout(emoji, text):
    return {
        "object": "block",
        "type": "callout",
        "callout": {"icon": {"type": "emoji", "emoji": emoji}, "rich_text": [rt(text)]},
    }


def bullet(bold_prefix, rest):
    return {
        "object": "block",
        "type": "bulleted_list_item",
        "bulleted_list_item": {"rich_text": [rt(bold_prefix, bold=True), rt(rest)]},
    }


def table_block(headers, rows):
    def row_obj(cells):
        return {"object": "block", "type": "table_row", "table_row": {"cells": [[rt(c)] for c in cells]}}

    return {
        "object": "block",
        "type": "table",
        "table": {
            "table_width": len(headers),
            "has_column_header": True,
            "has_row_header": False,
            "children": [row_obj(headers)] + [row_obj(r) for r in rows],
        },
    }


def build_blocks(report):
    regimes = report.get("regimes", [])
    best = regimes[-1] if regimes else {}
    r0_best = best.get("R0", {})

    blocks = [
        callout(
            "📈",
            f"Seeds S0={report.get('seeds_S0', 250)} · {report.get('monte_carlo_trials', 5000)} Bayesian MC worlds · "
            f"Target Regime R0 median: {r0_best.get('p50', 'N/A')} [P10–P90: {r0_best.get('p10', 'N/A')}–{r0_best.get('p90', 'N/A')}] "
            f"(P(R0>1) = {best.get('prob_R0_gt_10_pct', 0)}%)",
        ),
        heading(2, "Regime Comparison (Median P50 & 80% Posterior Band)"),
    ]

    headers = ["Regime", "Conv c (%)", "E[N]", "R0 (P50 [P10–P90])", "P(R0>1)", "2-Wave Sends (P50)"]
    rows = []
    for r in regimes:
        rows.append([
            r["name"],
            f"{r['conversion_c_pct']['p50']:.2f}%",
            f"{r['expected_outbound_N']['p50']:.2f}",
            f"{r['R0']['p50']:.2f} [{r['R0']['p10']:.2f}–{r['R0']['p90']:.2f}]",
            f"{r['prob_R0_gt_10_pct']:.1f}%",
            f"{int(round(r['two_wave_total_sends']['p50'])):,}",
        ])
    blocks.append(table_block(headers, rows))

    blocks.extend([
        heading(2, "Recommended Quota Policy"),
        paragraph(report.get("recommended_quota_policy", "Dynamic Proof-of-Care replenishment.")),
        heading(2, "Absorbing Markov Chain (FSM)"),
        {
            "object": "block",
            "type": "code",
            "code": {"language": "mermaid", "rich_text": [rt(FSM_MERMAID)]},
        },
        heading(2, "Ranked Architectural Interventions"),
        bullet("1. Hybrid Voice/Text In-App Reply: ", "Capture IG/WhatsApp WebView reciprocators before they bounce to native DM text (plugs A5)."),
        bullet("2. Guest-First Outbound Send: ", "Remove passkey 403 block before first outbound share; defer account save until after creation."),
        bullet("3. Gratitude Trio Queue: ", "Prompt 3 recipient names immediately post-reply to shift unconstrained degree E[D]."),
        bullet("4. Dynamic Proof-of-Care Quota: ", "Start at F0=6 and restore +1 on verified open, +2 on reply (99.7% unbounded, bot-capped at 6)."),
        bullet("5. Lightweight Reactivation Loop: ", "Web Push or optional contact for reply alerts and second-wave holiday nudges."),
    ])
    return blocks


def post_to_notion(api_key, title, blocks, parent_page_id=None, database_id=None):
    if database_id:
        parent = {"database_id": database_id}
        properties = {"Name": {"title": [rt(title)]}}
    elif parent_page_id:
        parent = {"page_id": parent_page_id}
        properties = {"title": {"title": [rt(title)]}}
    else:
        raise ValueError("Provide --parent-page-id (or NOTION_PARENT_PAGE_ID) or --database-id.")

    payload = json.dumps({"parent": parent, "properties": properties, "children": blocks}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.notion.com/v1/pages",
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Notion-Version": NOTION_VERSION,
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("url", data.get("id"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Notion API {e.code}: {body}") from e


def main():
    ap = argparse.ArgumentParser(description="Publish viral-fsm-architect simulation results to Notion.")
    ap.add_argument("--input", required=True, help="Path to JSON output from simulate_virality.py")
    ap.add_argument("--title", default="Virality FSM & Bayesian Simulation Report", help="Notion page title")
    ap.add_argument("--parent-page-id", default=os.environ.get("NOTION_PARENT_PAGE_ID", ""))
    ap.add_argument("--database-id", default=os.environ.get("NOTION_DATABASE_ID", ""))
    ap.add_argument("--dry-run", action="store_true", help="Print Notion blocks JSON without calling API")
    args = ap.parse_args()

    with open(args.input, "r", encoding="utf-8") as f:
        report = json.load(f)

    blocks = build_blocks(report)
    if args.dry_run:
        print(json.dumps({"title": args.title, "block_count": len(blocks), "blocks": blocks}, indent=2))
        return

    api_key = os.environ.get("NOTION_API_KEY", "").strip()
    if not api_key:
        sys.exit("Error: NOTION_API_KEY environment variable is not set.")

    url = post_to_notion(
        api_key=api_key,
        title=args.title,
        blocks=blocks,
        parent_page_id=args.parent_page_id.strip() or None,
        database_id=args.database_id.strip() or None,
    )
    print(f"Published to Notion: {url}")


if __name__ == "__main__":
    main()
