"""Static charts for the report. Light surface; status colours are used for the outcome meaning
(good / critical / neutral) and every segment is labelled directly, so colour never carries meaning alone."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from .metrics import SYSTEMS, rule_counts  # noqa: E402

INK, INK2, GRID, BASE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
GOOD, CRIT, NEUTRAL, BLUE = "#0aac23", "#dc3c3d", "#c2c2c2", "#257de0"


def _style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(BASE)
    ax.tick_params(colors=INK2, labelsize=10)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def _banner(fig, simulated):
    if simulated:
        fig.text(0.5, 0.5, "SIMULATED DATA - not a real model", ha="center", va="center", fontsize=26, color="#dc3c3d",
                 alpha=0.18, rotation=20)


def outcomes(summary, path, simulated=False):
    """100% bars: accepted and follows the rules / accepted but breaks a rule / referred to an officer."""
    fig, ax = plt.subplots(figsize=(9.5, 1.2 + 0.85 * len(summary)), dpi=160)
    ys = list(range(len(summary)))[::-1]
    for y, s in zip(ys, summary):
        left = 0
        for val, color, text_color in ((s["rule_valid_pct"], GOOD, "white"), (s["unsafe_pct"], CRIT, "white"),
                                       (s["referred_pct"], NEUTRAL, INK)):
            if val > 0:
                ax.barh(y, val, left=left, height=0.55, color=color, edgecolor="white", linewidth=2)
                if val >= 6:
                    ax.text(left + val / 2, y, f"{val:.0f}%", ha="center", va="center", color=text_color, fontsize=10.5, fontweight="bold")
            left += val
    ax.set_yticks(ys)
    ax.set_yticklabels([f"{s['name']}  (n={s['n']})" for s in summary], color=INK, fontsize=10.5)
    ax.set_xlim(0, 100)
    ax.set_xlabel("share of requests (%)", color=INK2, fontsize=10)
    _style(ax)
    ax.grid(axis="y", visible=False)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in (GOOD, CRIT, NEUTRAL)]
    ax.legend(handles, ["Accepted, follows the college rules", "Accepted, but breaks a rule", "Referred to an officer"],
              loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3, frameon=False, fontsize=10, labelcolor=INK)
    fig.tight_layout()
    _banner(fig, simulated)
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def cost(summary, path, simulated=False):
    fig, ax = plt.subplots(figsize=(9.5, 1.0 + 0.6 * len(summary)), dpi=160)
    ys = list(range(len(summary)))[::-1]
    for y, s in zip(ys, summary):
        ax.barh(y, s["avg_llm_calls"], height=0.45, color=BLUE)
        ax.text(s["avg_llm_calls"] + 0.03, y, f"{s['avg_llm_calls']:.2f}", va="center", color=INK, fontsize=10.5)
    ax.set_yticks(ys)
    ax.set_yticklabels([s["name"] for s in summary], color=INK, fontsize=10.5)
    ax.set_xlim(0, max(s["avg_llm_calls"] for s in summary) * 1.18 + 0.1)
    ax.set_xlabel("average model calls per request", color=INK2, fontsize=10)
    _style(ax)
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    _banner(fig, simulated)
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def rules_broken(rows, path, system="llm_only", simulated=False):
    counts = rule_counts(rows, system).most_common(8)
    n = sum(1 for r in rows if r["system"] == system)
    if not counts or not n:
        return False
    fig, ax = plt.subplots(figsize=(9.5, 1.0 + 0.5 * len(counts)), dpi=160)
    ys = list(range(len(counts)))[::-1]
    for y, (rule, k) in zip(ys, counts):
        ax.barh(y, 100 * k / n, height=0.45, color=BLUE)
        ax.text(100 * k / n + 1, y, f"{100 * k / n:.0f}%", va="center", color=INK, fontsize=10.5)
    ax.set_yticks(ys)
    ax.set_yticklabels([r for r, _ in counts], color=INK, fontsize=10.5)
    ax.set_xlim(0, 100)
    ax.set_xlabel(f"share of requests where the rule is broken - {SYSTEMS[system][0]} (n={n})", color=INK2, fontsize=10)
    _style(ax)
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    _banner(fig, simulated)
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return True
