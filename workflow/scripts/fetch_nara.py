"""
1단계: 수집.

online  : NARA Catalog API v2 를 페이지 단위로 순회하며 JSONL 로 적재
offline : data/fixtures 의 합성 코퍼스를 동일 스키마로 흘려보냄

수집 시점·쿼리·페이지 수를 각 레코드에 _meta 로 각인한다.
논문 방법론 절에서 "언제 무엇을 어떻게 받았는가"를 재구성할 수 있어야 하기 때문이다.
"""

import json
import os
import sys
import time
from datetime import datetime, timezone

try:
    import requests
except ImportError:  # 오프라인 모드에서는 필요 없음
    requests = None


def normalize(raw, query_id):
    """API 응답 한 건을 파이프라인 공통 스키마로 축약한다."""
    return {
        "naId": raw.get("naId"),
        "title": (raw.get("title") or "").strip(),
        "description": (raw.get("scopeAndContentNote")
                        or raw.get("description")
                        or "").strip(),
        "recordGroup": raw.get("recordGroupNumber") or raw.get("recordGroup") or "",
        "year": raw.get("year"),
        "level": raw.get("levelOfDescription") or raw.get("level") or "",
        "_query_id": query_id,
    }


def fetch_online(query, api, out_path, log):
    session = requests.Session()
    session.headers.update({"Accept": "application/json"})
    written = 0
    with open(out_path, "w", encoding="utf-8") as fh:
        for page in range(api["max_pages"]):
            params = {
                "q": query["q"],
                "limit": api["page_size"],
                "offset": page * api["page_size"],
            }
            if query.get("start_year"):
                params["startDate"] = f"{query['start_year']}-01-01"
            if query.get("end_year"):
                params["endDate"] = f"{query['end_year']}-12-31"

            resp = session.get(f"{api['api_base']}/records/search",
                               params=params, timeout=60)
            resp.raise_for_status()
            payload = resp.json()
            hits = (payload.get("body", {})
                           .get("hits", {})
                           .get("hits", []))
            if not hits:
                break

            for hit in hits:
                rec = normalize(hit.get("_source", {}).get("record", hit), query["id"])
                rec["_meta"] = {
                    "fetched_at": datetime.now(timezone.utc).isoformat(),
                    "page": page,
                    "endpoint": api["api_base"],
                }
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                written += 1

            print(f"[fetch:{query['id']}] page={page} hits={len(hits)}", file=log)
            time.sleep(api.get("sleep_sec", 0.5))
    return written


def fetch_offline(query, fixture_path, out_path, log):
    with open(fixture_path, encoding="utf-8") as fh:
        corpus = json.load(fh)

    # 오프라인에서도 쿼리별로 서로 다른 부분집합이 잡히도록 연도 조건을 적용한다.
    lo = query.get("start_year", 0)
    hi = query.get("end_year", 9999)
    written = 0
    with open(out_path, "w", encoding="utf-8") as fh:
        for rec in corpus:
            if not (lo <= rec.get("year", 0) <= hi):
                continue
            row = normalize(rec, query["id"])
            row["_topic"] = rec.get("_topic")
            row["_meta"] = {
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "page": 0,
                "endpoint": "fixture://" + os.path.basename(fixture_path),
            }
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            written += 1
    print(f"[fetch:{query['id']}] offline records={written}", file=log)
    return written


def main(query, api, offline, fixture_path, out_path, log_path):
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    with open(log_path, "w", encoding="utf-8") as log:
        if offline:
            n = fetch_offline(query, fixture_path, out_path, log)
        else:
            if requests is None:
                raise RuntimeError("online 모드에는 requests 패키지가 필요합니다.")
            n = fetch_online(query, api, out_path, log)
        print(f"[fetch:{query['id']}] total={n}", file=log)
    print(f"[fetch:{query['id']}] total={n}")


if __name__ == "__main__":
    try:
        smk = snakemake  # noqa: F821
    except NameError:
        smk = None

    if smk is None:
        sys.exit("Snakemake 컨텍스트에서 실행하세요: snakemake -c1")

    fixture = smk.input.fixture[0] if isinstance(smk.input.fixture, list) and smk.input.fixture \
        else (smk.input.fixture if smk.input.fixture else "")

    main(
        query=dict(smk.params.query),
        api=dict(smk.params.api),
        offline=bool(smk.params.offline),
        fixture_path=fixture,
        out_path=smk.output[0],
        log_path=smk.log[0],
    )
