"""Summary chart posted with the Slack run card (slack_charts/summary_combined.png).

Same chart as the suites' own conftest copies (taken from HQSmokeTests/testCases/conftest.py),
for suites that don't define their own.
"""
import base64
from io import BytesIO
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def save_summary_charts(stats):
    from pathlib import Path
    out_dir = Path("slack_charts")
    out_dir.mkdir(exist_ok=True)

    passed = stats.get("passed", 0)
    failed = stats.get("failed", 0)
    skipped = stats.get("skipped", 0)
    reruns = stats.get("reruns", 0)

    # --- Pie chart with legend ---
    pie_labels = ["Passed", "Failed", "Skipped"]
    pie_sizes = [passed, failed, skipped]
    pie_colors = ["#66bb6a", "#ef5350", "#fad000"]

    fig, ax = plt.subplots()
    wedges, texts = ax.pie(
        pie_sizes,
        labels=None,
        colors=pie_colors,
        startangle=90,
        wedgeprops=dict(width=0.4)
    )
    ax.axis("equal")
    ax.set_title("Test Summary")

    # Add legend with counts
    ax.legend(
        [f"Passed: {passed}", f"Failed: {failed}", f"Skipped: {skipped}"],
        loc="lower center",
        ncol=3,
        bbox_to_anchor=(0.5, -0.15)
    )

    fig.savefig(out_dir / "summary_pie.png", bbox_inches="tight")
    plt.close(fig)

    # --- Bar chart with labels + legend ---
    bar_path = None
    if failed > 0 or reruns > 0:   # ✅ only generate if needed
        fig, ax = plt.subplots()
        bars = ax.bar(
            ["Failed", "Reruns"],
            [failed, reruns],
            color=["#ef5350", "#ffa726"]
        )
        ax.set_ylabel("Number of Tests")
        ax.set_title("Failures and Reruns")

        # ax.set_xticks([0, 1])
        # ax.set_xticklabels(["Failed", "Reruns"])
        #
        #
        # # Add counts above bars
        # for label, bar in zip(["Failed", "Reruns"], bars):
        #     height = bar.get_height()
        #     ax.text(
        #         bar.get_x() + bar.get_width() / 2,
        #         height + 0.05,
        #         f"{label}: {int(height)}",  # <-- include label + value
        #         ha="center",
        #         va="bottom",
        #         fontsize=10,
        #         fontweight="bold"
        #         )

        # Legend with counts
        ax.legend(
            [bars[0], bars[1]],  # handles
            [f"Failed: {failed}", f"Reruns: {reruns}"],  # labels
            loc="lower center",
            ncol=2,
            bbox_to_anchor=(0.5, -0.15)
            )

        bar_path = out_dir / "summary_bar.png"
        fig.savefig(bar_path, bbox_inches="tight")
        plt.close(fig)

    # --- Combine ---
    combine_charts(
        pie_path=out_dir / "summary_pie.png",
        bar_path=bar_path,
        combined_path=out_dir / "summary_combined.png"
    )


def combine_charts(pie_path="slack_charts/summary_pie.png",
                   bar_path=None,
                   combined_path="slack_charts/summary_combined.png"):
    """Combine pie and bar charts side by side if bar exists, else only pie."""
    from PIL import Image

    pie = Image.open(pie_path)

    if bar_path and Path(bar_path).exists():
        bar = Image.open(bar_path)
        bar = bar.resize((bar.width * pie.height // bar.height, pie.height))
        combined = Image.new("RGB", (pie.width + bar.width, pie.height), (255, 255, 255))
        combined.paste(pie, (0, 0))
        combined.paste(bar, (pie.width, 0))
    else:
        # Only pie chart
        combined = pie.copy()

    combined.save(combined_path)
    print(f"✅ Combined chart saved to {combined_path}")
