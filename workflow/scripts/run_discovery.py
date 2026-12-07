"""
3단계: 발굴(discovery).

두 가지 방법으로 각 쿼리에 대해 전체 레코드를 랭킹한다.

  lexical   — TF-IDF 코사인. 기존 카탈로그 검색에 대응하는 베이스라인.
  embedding — 문장 임베딩 코사인. 제안 방법.

임베딩 모델이 설치되어 있지 않은 환경(심사자 재현 환경 포함)에서도
파이프라인이 멈추지 않도록 해싱 기반 결정적 대체 경로를 둔다.
어느 경로를 탔는지는 산출물의 backend 컬럼에 남으므로, 결과를 볼 때
모델 기반 수치인지 대체 경로 수치인지 혼동할 여지가 없다.
"""

import os
import sys

import numpy as np
import pandas as pd
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import HashingVectorizer, TfidfVectorizer
from sklearn.preprocessing import normalize as l2norm


# ------------------------------------------------------------------
#  벡터화 백엔드
# ------------------------------------------------------------------
def vectorize_lexical(texts, queries):
    vec = TfidfVectorizer(ngram_range=(1, 2), min_df=1, sublinear_tf=True)
    doc_mat = vec.fit_transform(texts)
    qry_mat = vec.transform(queries)
    return l2norm(doc_mat), l2norm(qry_mat), "tfidf"


def vectorize_embedding(texts, queries, model_name, fallback, seed):
    try:
        from sentence_transformers import SentenceTransformer

        model = SentenceTransformer(model_name)
        doc_mat = model.encode(texts, normalize_embeddings=True,
                               show_progress_bar=False)
        qry_mat = model.encode(queries, normalize_embeddings=True,
                               show_progress_bar=False)
        return np.asarray(doc_mat), np.asarray(qry_mat), f"sbert:{model_name}"
    except Exception as exc:  # 미설치 · 다운로드 실패 등
        if fallback != "hashing":
            raise
        print(f"[discover] 임베딩 모델 사용 불가({exc.__class__.__name__}) "
              f"-> 해싱 대체 경로 사용")
        hv = HashingVectorizer(n_features=2 ** 15, alternate_sign=False,
                               ngram_range=(1, 2), norm=None)
        doc_raw = hv.transform(texts)
        qry_raw = hv.transform(queries)
        svd = TruncatedSVD(n_components=128, random_state=seed)
        doc_mat = l2norm(svd.fit_transform(doc_raw))
        qry_mat = l2norm(svd.transform(qry_raw))
        return doc_mat, qry_mat, "hashing-svd128"


# ------------------------------------------------------------------
def rank(doc_mat, qry_mat, record_ids, query_ids, method, backend):
    scores = qry_mat @ doc_mat.T
    if hasattr(scores, "toarray"):       # 희소 행렬(TF-IDF) 경로
        scores = scores.toarray()
    scores = np.asarray(scores)
    if scores.ndim == 1:
        scores = scores.reshape(1, -1)

    frames = []
    for qi, qid in enumerate(query_ids):
        s = scores[qi]
        order = np.argsort(-s, kind="stable")
        frames.append(
            pd.DataFrame(
                {
                    "query_id": qid,
                    "record_id": np.asarray(record_ids)[order],
                    "score": s[order],
                    "rank": np.arange(1, len(order) + 1),
                    "method": method,
                    "backend": backend,
                }
            )
        )
    return pd.concat(frames, ignore_index=True)


def main(records_path, out_path, method, cfg, queries, seed, log_path):
    for p in (out_path, log_path):
        os.makedirs(os.path.dirname(p), exist_ok=True)

    np.random.seed(seed)
    df = pd.read_parquet(records_path)
    texts = df["_text"].tolist()
    record_ids = df["naId"].tolist()

    query_ids = [q["id"] for q in queries]
    query_texts = [q["q"].lower() for q in queries]

    if method == "lexical":
        doc_mat, qry_mat, backend = vectorize_lexical(texts, query_texts)
    elif method == "embedding":
        doc_mat, qry_mat, backend = vectorize_embedding(
            texts, query_texts, cfg["embedding_model"],
            cfg.get("embedding_fallback", "hashing"), seed,
        )
    else:
        raise ValueError(f"알 수 없는 방법: {method}")

    ranking = rank(doc_mat, qry_mat, record_ids, query_ids, method, backend)
    ranking.to_parquet(out_path, index=False)

    msg = (f"[discover:{method}] backend={backend} "
           f"docs={len(record_ids)} queries={len(query_ids)} "
           f"rows={len(ranking)}")
    with open(log_path, "w", encoding="utf-8") as log:
        print(msg, file=log)
    print(msg)


if __name__ == "__main__":
    try:
        smk = snakemake  # noqa: F821
    except NameError:
        sys.exit("Snakemake 컨텍스트에서 실행하세요.")

    main(
        records_path=smk.input.records,
        out_path=smk.output.ranking,
        method=smk.params.method,
        cfg=dict(smk.params.cfg),
        queries=[dict(q) for q in smk.params.queries],
        seed=int(smk.params.seed),
        log_path=smk.log[0],
    )
