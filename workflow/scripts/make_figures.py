"""
6단계: 그림.

그림은 eval_raw.json 만 읽는다. 수치를 손으로 옮겨 적는 경로를 두지 않기 위함이다.
저널 요구에 맞춰 dpi·폰트만 여기서 조정하면 되고, 원고 쪽은 건드릴 필요가 없다.
"""

import json
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

plt.rcParams.update(
    {
        "figure.dpi": 200,
        "savefig.dpi": 300,
        "font.size": 9,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "grid.linewidth": 0.5,
        "axes.unicode_minus": False,
    }
)


def setup_font():
    """
    한글 폰트가 있으면 국문 축 라벨을, 없으면 영문 라벨을 쓴다.
    심사자 환경에 한글 폰트가 없어도 네모 상자(tofu)가 찍히지 않게 하기 위함이다.
    """
    from matplotlib import font_manager

    preferred = [
        "Noto Sans CJK KR", "Noto Sans KR", "NanumGothic", "NanumBarunGothic",
        "Malgun Gothic", "AppleGothic", "Noto Sans CJK JP", "IPAGothic",
    ]
    available = {f.name for f in font_manager.fontManager.ttflist}
    for name in preferred:
        if name in available:
            plt.rcParams["font.family"] = name
            return True
    return False


KO = setup_font()
TXT = {
    "xlabel_k": "k (상위 k건)" if KO else "k (top-k)",
    "ylabel_recall": "Recall@k (판정 풀 기준)" if KO else "Recall@k (judged pool)",
    "ylabel_value": "값 (95% 부트스트랩 CI)" if KO else "Value (95% bootstrap CI)",
}

LABEL = {"lexical": "Lexical (TF-IDF)", "embedding": "Embedding"}
COLOR = {"lexical": "#8c8c8c", "embedding": "#1f4e79"}


def fig_recall_curve(raw, top_k, out_path):
    fig, ax = plt.subplots(figsize=(5.2, 3.4))
    for method, res in raw["methods"].items():
        ys = [res["point"][str(k)]["recall"] for k in top_k]
        lo = [res["ci"][str(k)]["recall"]["lo"] for k in top_k]
        hi = [res["ci"][str(k)]["recall"]["hi"] for k in top_k]
        ax.plot(top_k, ys, marker="o", markersize=4,
                label=LABEL.get(method, method), color=COLOR.get(method))
        ax.fill_between(top_k, lo, hi, alpha=0.15, color=COLOR.get(method),
                        linewidth=0)
    ax.set_xlabel("k (상위 k건)")
    ax.set_ylabel("Recall@k (판정 풀 기준)")
    ax.set_ylim(0, 1.02)
    ax.set_xticks(top_k)
    ax.legend(frameon=False, loc="lower right")
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)


def fig_method_comparison(raw, out_path):
    k = str(raw["primary_k"])
    metrics = ["precision", "recall", "ndcg"]
    names = {"precision": f"P@{k}", "recall": f"R@{k}", "ndcg": f"nDCG@{k}"}
    methods = list(raw["methods"])

    fig, ax = plt.subplots(figsize=(5.2, 3.4))
    width = 0.8 / max(len(methods), 1)
    for mi, method in enumerate(methods):
        res = raw["methods"][method]
        xs = [i + mi * width for i in range(len(metrics))]
        ys = [res["point"][k][m] for m in metrics]
        err_lo = [ys[j] - res["ci"][k][m]["lo"] for j, m in enumerate(metrics)]
        err_hi = [res["ci"][k][m]["hi"] - ys[j] for j, m in enumerate(metrics)]
        ax.bar(xs, ys, width=width * 0.9, label=LABEL.get(method, method),
               color=COLOR.get(method), edgecolor="none")
        ax.errorbar(xs, ys, yerr=[err_lo, err_hi], fmt="none",
                    ecolor="#333333", elinewidth=0.8, capsize=2)

    ax.set_xticks([i + width * (len(methods) - 1) / 2 for i in range(len(metrics))])
    ax.set_xticklabels([names[m] for m in metrics])
    ax.set_ylabel("값 (95% 부트스트랩 CI)")
    ax.set_ylim(0, 1.02)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)


def main(eval_raw_path, out_fig1, out_fig2, top_k, log_path):
    for p in (out_fig1, out_fig2, log_path):
        os.makedirs(os.path.dirname(p), exist_ok=True)

    with open(eval_raw_path, encoding="utf-8") as fh:
        raw = json.load(fh)

    fig_recall_curve(raw, top_k, out_fig1)
    fig_method_comparison(raw, out_fig2)

    msg = f"[figures] {os.path.basename(out_fig1)}, {os.path.basename(out_fig2)} 생성"
    with open(log_path, "w", encoding="utf-8") as log:
        print(msg, file=log)
    print(msg)


if __name__ == "__main__":
    try:
        smk = snakemake  # noqa: F821
    except NameError:
        sys.exit("Snakemake 컨텍스트에서 실행하세요.")

    main(
        eval_raw_path=smk.input.eval_raw,
        out_fig1=smk.output.fig1,
        out_fig2=smk.output.fig2,
        top_k=list(smk.params.top_k),
        log_path=smk.log[0],
    )
