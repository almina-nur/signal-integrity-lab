import json

from .experiment import IMPACTS, SCENARIOS, benchmark, run


def write_report(output):
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    from matplotlib.ticker import PercentFormatter
    import numpy as np

    output.mkdir(parents=True, exist_ok=True)
    results = benchmark()
    (output / "benchmark.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    fig, (learning, risk) = plt.subplots(1, 2, figsize=(11.4, 4.3), layout="constrained")
    fig.suptitle("Signal Integrity Lab · Reproducible model benchmark", x=0.06, ha="left", fontsize=15, fontweight="bold")
    learning.plot(np.arange(1, len(results["loss"]) + 1), results["loss"], color="#066963", linewidth=2)
    learning.set(title="NumPy MLP training", xlabel="Epoch", ylabel="Binary cross-entropy")
    for label, color in (("clean", "#066963"), ("noisy", "#a44f21"), ("stress", "#565a9d")):
        cohort = results["cohorts"][label]
        coverage = [point["accepted"] / cohort["size"] for point in cohort["points"]]
        errors = [point["errors"] / point["accepted"] if point["accepted"] else np.nan for point in cohort["points"]]
        risk.plot(coverage, errors, label=label.capitalize(), color=color, linewidth=1.8)
    risk.set(title="Which predictions survive a stricter threshold?", xlabel="Share of test cases accepted", ylabel="Error rate among accepted predictions", xlim=(-.01, 1.02), ylim=(-.02, 1.02))
    risk.xaxis.set_major_formatter(PercentFormatter(xmax=1))
    risk.yaxis.set_major_formatter(PercentFormatter(xmax=1))
    risk.legend(loc="upper right", frameon=False)
    for axes in (learning, risk):
        axes.spines[["top", "right"]].set_visible(False)
        axes.grid(axis="y", color="#e1e6ec", linewidth=.7)
        axes.set_axisbelow(True)
    fig.savefig(output / "benchmark.png", dpi=185)
    plt.close(fig)


def write_demo(output, web):
    data = {"benchmark": benchmark(), "frames": {}, "sessions": {}}
    for impact in IMPACTS:
        data["frames"][impact] = run(impact, "clean")["frames"]
        data["sessions"][impact] = {scenario: run(impact, scenario, include_frames=False) for scenario in SCENARIOS}
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    html = (web / "index.html").read_text(encoding="utf-8")
    css = (web / "style.css").read_text(encoding="utf-8")
    script = (web / "app.js").read_text(encoding="utf-8")
    html = html.replace('<link rel="stylesheet" href="style.css">', f"<style>\n{css}</style>")
    html = html.replace('<script src="app.js" defer></script>', f'<script type="application/json" id="offline-data">{payload}</script>\n<script>\n{script}</script>')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html, encoding="utf-8")
