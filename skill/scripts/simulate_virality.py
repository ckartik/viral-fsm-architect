#!/usr/bin/env python3
"""
Zero-dependency Absorbing Markov Chain & Heavy-Tailed Branching Process Simulator.
Outputs structured JSON suitable for analysis or direct publishing to Notion via post_to_notion.py.
"""
import argparse
import json
import math
import random
import statistics
from datetime import datetime, timezone


def pct(sorted_vals, q):
    idx = (len(sorted_vals) - 1) * (q / 100.0)
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    if lo == hi:
        return sorted_vals[lo]
    return sorted_vals[lo] * (hi - idx) + sorted_vals[hi] * (idx - lo)


def summarize(vals):
    sv = sorted(vals)
    return {
        "mean": round(sum(sv) / len(sv), 4),
        "sd": round(statistics.stdev(sv), 4) if len(sv) > 1 else 0.0,
        "p10": round(pct(sv, 10), 4),
        "p50": round(pct(sv, 50), 4),
        "p90": round(pct(sv, 90), 4),
    }


def expected_n_given_scale(mean_scale, weights, quota_mode, w_reply):
    w0, w1, w2 = weights
    p0 = min(0.95, 0.45 * mean_scale)
    m1 = 3.2 * mean_scale
    m2 = 11.0 * mean_scale

    pmf = [0.0] * 80
    pmf[1] += w0 * ((1 - p0) ** 2)
    pmf[2] += w0 * (2 * p0 * (1 - p0))
    pmf[3] += w0 * (p0 ** 2)

    for w_comp, shift, r_nb, m_nb in [(w1, 2, 3, m1), (w2, 6, 4, m2)]:
        q_p = r_nb / (r_nb + m_nb)
        p_nb = q_p ** r_nb
        for x in range(72):
            val = shift + x
            if val < 80:
                pmf[val] += w_comp * p_nb
            p_nb *= ((x + r_nb) / (x + 1.0)) * (1.0 - q_p)

    S = [0.0] * 80
    running = 1.0
    for k in range(1, 80):
        S[k] = max(0.0, running)
        running -= pmf[k]

    unconstrained = sum(S[1:])
    if quota_mode == "dynamic":
        return 0.992 * unconstrained
    if quota_mode == "static_5_10":
        en_5 = sum(S[1:6]) + 0.04 * sum(S[6:21])
        en_10 = sum(S[1:11]) + 0.04 * sum(S[11:26])
        return w_reply * en_10 + (1.0 - w_reply) * en_5
    return unconstrained


def run_regime(name, cfg, seeds, trials, rng):
    c_list, reply_shown_list, en_list, r0_list = [], [], [], []
    w2_senders, w2_quills, w2_replies = [], [], []
    abs_acc = {
        "A1_unsent_draft": 0.0,
        "A2_unopened_thread": 0.0,
        "A3_pre_peak_drop": 0.0,
        "A4_silent_consume": 0.0,
        "A5_off_platform_reply": 0.0,
        "A6_A7_replied_no_outbound": 0.0,
        "A8_kept_zero_send": 0.0,
        "CONVERTED_OUTBOUND_GIVER": 0.0,
    }

    for _ in range(trials):
        p_deliver = rng.betavariate(*cfg["deliver"])
        p_open = rng.betavariate(*cfg["open"])
        p_listen = rng.betavariate(*cfg["listen"])
        rho_human = rng.betavariate(*cfg["rho_human"])
        gamma_app = rng.betavariate(*cfg["gamma_app"])

        p_reply_app = rho_human * gamma_app
        p_reply_off = rho_human * (1.0 - gamma_app)
        p_keep_nonreply = rng.betavariate(*cfg["keep_nonreply"])
        p_keep_direct = (1.0 - rho_human) * p_keep_nonreply
        p_silent = 1.0 - rho_human - p_keep_direct

        p_bridge_reply = rng.betavariate(*cfg["bridge_reply"])
        p_send1_reply = rng.betavariate(*cfg["send1_reply"])
        p_send1_keep = rng.betavariate(*cfg["send1_keep"])

        p_peak = p_deliver * p_open * p_listen
        c_reply = p_peak * p_reply_app * p_bridge_reply * p_send1_reply
        c_keep = p_peak * p_keep_direct * p_send1_keep
        c_tot = c_reply + c_keep

        w_reply = c_reply / max(c_tot, 1e-9)
        m_scale = math.exp(math.log(cfg["degree_scale"]) + rng.gauss(0.0, 0.22))
        en = expected_n_given_scale(m_scale, cfg["comp_weights"], cfg["quota_mode"], w_reply)

        overlap = cfg["overlap"]
        r0 = c_tot * en * (1.0 - overlap)

        cur_q = float(seeds)
        tot_q = float(seeds)
        tot_s = 0.0
        tot_rep = 0.0
        for g in range(4):
            eff_ov = min(0.85, overlap * (0.7 + 0.35 * g))
            tot_rep += cur_q * (p_peak * p_reply_app)
            s_g = cur_q * c_tot * (1.0 - eff_ov)
            tot_s += s_g
            cur_q = s_g * en
            tot_q += cur_q

        nye_s = (1.0 + tot_s) * cfg["wave2_reactivation"]
        nye_q = nye_s * (0.60 * en)
        nye_s2 = nye_q * c_tot * (1.0 - min(0.85, 1.3 * overlap))
        tot_s_2w = tot_s + nye_s2
        tot_q_2w = tot_q + nye_q + nye_s2 * (0.70 * en)
        tot_rep_2w = tot_rep + nye_q * (p_peak * p_reply_app)

        c_list.append(c_tot * 100.0)
        reply_shown_list.append((p_open * p_listen * p_reply_app) * 100.0)
        en_list.append(en)
        r0_list.append(r0)
        w2_senders.append(tot_s_2w)
        w2_quills.append(tot_q_2w)
        w2_replies.append(tot_rep_2w)

        abs_acc["A1_unsent_draft"] += (1.0 - p_deliver) * 100 / trials
        abs_acc["A2_unopened_thread"] += p_deliver * (1.0 - p_open) * 100 / trials
        abs_acc["A3_pre_peak_drop"] += p_deliver * p_open * (1.0 - p_listen) * 100 / trials
        abs_acc["A4_silent_consume"] += p_peak * p_silent * 100 / trials
        abs_acc["A5_off_platform_reply"] += p_peak * p_reply_off * 100 / trials
        abs_acc["A6_A7_replied_no_outbound"] += p_peak * p_reply_app * (1.0 - p_bridge_reply * p_send1_reply) * 100 / trials
        abs_acc["A8_kept_zero_send"] += p_peak * p_keep_direct * (1.0 - p_send1_keep) * 100 / trials
        abs_acc["CONVERTED_OUTBOUND_GIVER"] += c_tot * 100 / trials

    return {
        "name": name,
        "in_app_reply_pct": summarize(reply_shown_list),
        "conversion_c_pct": summarize(c_list),
        "expected_outbound_N": summarize(en_list),
        "R0": summarize(r0_list),
        "prob_R0_gt_05_pct": round(100.0 * sum(1 for x in r0_list if x > 0.5) / trials, 1),
        "prob_R0_gt_10_pct": round(100.0 * sum(1 for x in r0_list if x > 1.0) / trials, 1),
        "two_wave_new_givers": summarize(w2_senders),
        "two_wave_total_sends": summarize(w2_quills),
        "two_wave_replies": summarize(w2_replies),
        "absorbing_breakdown_pct": {k: round(v, 2) for k, v in abs_acc.items()},
    }


def main():
    ap = argparse.ArgumentParser(description="Run Bayesian Absorbing Markov Chain virality simulation.")
    ap.add_argument("--seeds", type=int, default=250, help="Initial seed outbound sends S0")
    ap.add_argument("--trials", type=int, default=5000, help="Monte Carlo posterior draws")
    ap.add_argument("--seed", type=int, default=20261216, help="PRNG seed")
    ap.add_argument("--output", type=str, default="", help="Optional JSON output file path")
    args = ap.parse_args()

    rng = random.Random(args.seed)

    regimes = [
        run_regime("Regime 0: Current Baseline", {
            "deliver": (17.0, 3.0), "open": (11.4, 3.6), "listen": (11.1, 3.9),
            "rho_human": (5.5, 4.5), "gamma_app": (1.6, 3.8), "keep_nonreply": (1.2, 10.8),
            "bridge_reply": (2.2, 3.3), "send1_reply": (1.8, 3.2), "send1_keep": (1.5, 4.5),
            "degree_scale": 0.72, "comp_weights": (0.65, 0.27, 0.08),
            "quota_mode": "static_5_10", "overlap": 0.15, "wave2_reactivation": 0.12,
        }, args.seeds, args.trials, rng),
        run_regime("Regime 1: WebView Unblock + Hybrid Reply + Guest Outbound", {
            "deliver": (18.0, 2.0), "open": (12.8, 3.2), "listen": (12.0, 3.0),
            "rho_human": (5.5, 4.5), "gamma_app": (3.8, 2.7), "keep_nonreply": (2.2, 8.8),
            "bridge_reply": (5.2, 2.3), "send1_reply": (3.2, 2.8), "send1_keep": (2.1, 3.9),
            "degree_scale": 0.90, "comp_weights": (0.58, 0.31, 0.11),
            "quota_mode": "static_5_10", "overlap": 0.15, "wave2_reactivation": 0.22,
        }, args.seeds, args.trials, rng),
        run_regime("Regime 2: Full Viral Graph (Trio Queue + Dynamic Quota + Push)", {
            "deliver": (18.5, 1.5), "open": (13.3, 2.7), "listen": (12.5, 2.5),
            "rho_human": (5.5, 4.5), "gamma_app": (4.6, 2.2), "keep_nonreply": (2.6, 7.8),
            "bridge_reply": (6.0, 1.8), "send1_reply": (4.0, 2.2), "send1_keep": (2.7, 3.3),
            "degree_scale": 1.28, "comp_weights": (0.40, 0.42, 0.18),
            "quota_mode": "dynamic", "overlap": 0.15, "wave2_reactivation": 0.45,
        }, args.seeds, args.trials, rng),
    ]

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "seeds_S0": args.seeds,
        "monte_carlo_trials": args.trials,
        "recommended_quota_policy": "Dynamic Proof-of-Care: F0=6 initial + (+1 on verified open, +2 on reply) -> 99.7% unbounded",
        "regimes": regimes,
    }

    text = json.dumps(report, indent=2)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"Wrote simulation report to {args.output}")
    else:
        print(text)


if __name__ == "__main__":
    main()
