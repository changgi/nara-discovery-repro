"""
합성 fixture 생성기.

목적: 네트워크·실데이터 없이도 파이프라인 전체가 끝까지 도는지 검증한다.
      실데이터로 전환할 때는 config 의 project.offline 을 false 로 바꾸기만 하면 되고,
      이 스크립트의 산출물 스키마가 곧 실데이터가 맞춰야 할 계약(contract)이다.

산출 스키마
  corpus  : [{naId, title, description, recordGroup, year, level}]
  annot   : record_id, query_id, coder_a, coder_b
"""

import json
import os
import random
import sys

TOPIC_VOCAB = {
    "military_government": [
        "military government", "civil affairs", "ordinance", "provincial",
        "administration", "directive", "occupation", "proclamation",
    ],
    "korean_war_ops": [
        "operations", "regiment", "infantry", "combat", "battalion",
        "casualty", "deployment", "front line",
    ],
    "refugee_relief": [
        "refugee", "relief", "civilian", "evacuation", "shelter",
        "food distribution", "welfare", "orphan",
    ],
    "photographic": [
        "photograph", "negative", "still picture", "caption", "print",
        "album", "image", "roll",
    ],
    "diplomatic": [
        "embassy", "legation", "treaty", "correspondence", "dispatch",
        "consular", "memorandum", "agreement",
    ],
    "economic_aid": [
        "aid", "reconstruction", "economic", "supply", "procurement",
        "budget", "assistance", "program",
    ],
}

RECORD_GROUPS = ["RG 59", "RG 111", "RG 242", "RG 319", "RG 331", "RG 407"]
LEVELS = ["item", "fileUnit", "series"]


def build_corpus(n_records, n_topics, rng):
    topics = list(TOPIC_VOCAB)[:n_topics]
    corpus = []
    for i in range(n_records):
        topic = rng.choice(topics)
        vocab = TOPIC_VOCAB[topic]
        noise = rng.choice([v for t in topics if t != topic for v in TOPIC_VOCAB[t]])
        title_terms = rng.sample(vocab, k=min(4, len(vocab)))
        desc_terms = rng.sample(vocab, k=min(5, len(vocab))) + [noise]
        corpus.append(
            {
                "naId": 1000000 + i,
                "title": " ".join(title_terms).title(),
                "description": (
                    "Records relating to " + ", ".join(desc_terms) + " in Korea."
                ),
                "recordGroup": rng.choice(RECORD_GROUPS),
                "year": rng.randint(1945, 1953),
                "level": rng.choice(LEVELS),
                "_topic": topic,  # 정답 라벨 생성용, 파이프라인 본체는 사용하지 않음
            }
        )
    return corpus


def build_annotations(corpus, n_annotated, disagreement_rate, rng):
    """
    두 명의 코더가 독립적으로 관련성(0/1)을 판정한 상황을 모사한다.
    coder_a 는 잠재 정답에 가깝고, coder_b 는 일정 비율로 이견을 보인다.
    """
    query_topics = {
        "korea_liberation": "military_government",
        "korean_war": "korean_war_ops",
        "usamgik": "military_government",
    }
    sampled = rng.sample(corpus, k=min(n_annotated, len(corpus)))
    rows = []
    for rec in sampled:
        query_id = rng.choice(list(query_topics))
        truth = int(rec["_topic"] == query_topics[query_id])
        a = truth if rng.random() > 0.05 else 1 - truth
        b = a if rng.random() > disagreement_rate else 1 - a
        rows.append(
            {
                "record_id": rec["naId"],
                "query_id": query_id,
                "coder_a": a,
                "coder_b": b,
            }
        )
    return rows


def main(corpus_path, annot_path, seed, fx):
    rng = random.Random(seed)
    corpus = build_corpus(fx["n_records"], fx["n_topics"], rng)
    annots = build_annotations(
        corpus, fx["n_annotated"], fx["disagreement_rate"], rng
    )

    os.makedirs(os.path.dirname(corpus_path), exist_ok=True)
    os.makedirs(os.path.dirname(annot_path), exist_ok=True)

    with open(corpus_path, "w", encoding="utf-8") as fh:
        json.dump(corpus, fh, ensure_ascii=False, indent=1)

    with open(annot_path, "w", encoding="utf-8") as fh:
        fh.write("record_id,query_id,coder_a,coder_b\n")
        for r in annots:
            fh.write(
                f"{r['record_id']},{r['query_id']},{r['coder_a']},{r['coder_b']}\n"
            )

    print(f"[fixtures] corpus={len(corpus)} annotations={len(annots)} seed={seed}")


if __name__ == "__main__":
    try:
        smk = snakemake  # noqa: F821  (Snakemake 가 주입)
    except NameError:
        smk = None

    if smk is not None:
        sys.stdout = open(smk.log[0], "w", encoding="utf-8")
        main(
            smk.output.corpus,
            smk.output.annot,
            smk.params.seed,
            dict(smk.params.cfg),
        )
    else:
        main(
            "data/fixtures/nara_sample.json",
            "data/annotations/annotations.csv",
            20260729,
            {"n_records": 400, "n_topics": 6, "n_annotated": 150,
             "disagreement_rate": 0.12},
        )
