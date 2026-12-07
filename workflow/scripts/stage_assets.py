"""
7.5단계: 원고 자산 스테이징.

그림·표·stats.json 을 manuscript/_assets/ 로 복사한다.

왜 필요한가: 원고에서 ../results/ 를 직접 참조하면 Quarto 가 만드는
JATS/MECA 번들에 '../results/figures/...' 같은 경로가 그대로 들어가
번들 밖을 가리키게 된다. 저널에 제출하면 그림이 깨진 채로 도착한다.
원고 디렉터리 안에 자산을 두면 번들이 자기완결적으로 만들어진다.

복사본은 생성물이므로 git 에 올리지 않는다(.gitignore).
"""

import json
import os
import shutil
import sys


def main(figures, tables, stats, out_dir, log_path):
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(os.path.dirname(log_path), exist_ok=True)

    copied = []
    for src in list(figures) + list(tables) + [stats]:
        dst = os.path.join(out_dir, os.path.basename(src))
        shutil.copy2(src, dst)
        copied.append(os.path.basename(dst))

    # 스테이징 시각을 남겨 원고 렌더가 어느 실행의 산출물을 쓴 것인지 추적한다
    with open(stats, encoding="utf-8") as fh:
        prov = json.load(fh).get("_provenance", {})
    with open(os.path.join(out_dir, "STAGED.txt"), "w", encoding="utf-8") as fh:
        fh.write(f"config_hash={prov.get('config_sha256_12', '?')}\n")
        fh.write(f"generated_at={prov.get('generated_at', '?')}\n")
        fh.write(f"files={len(copied)}\n")

    msg = f"[stage] {len(copied)}개 자산 -> {out_dir}"
    with open(log_path, "w", encoding="utf-8") as log:
        print(msg, file=log)
        for name in copied:
            print(f"  - {name}", file=log)
    print(msg)


if __name__ == "__main__":
    try:
        smk = snakemake  # noqa: F821
    except NameError:
        sys.exit("Snakemake 컨텍스트에서 실행하세요.")

    main(
        figures=list(smk.input.figures),
        tables=list(smk.input.tables),
        stats=smk.input.stats,
        out_dir=smk.params.out_dir,
        log_path=smk.log[0],
    )