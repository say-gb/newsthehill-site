#!/usr/bin/env python3
"""주간 장바구니 물가 — aT(KAMIS) '일별 도·소매 가격정보'(data.go.kr 15156057) 수집.

사용: DATA_GO_KR_KEY=<일반 인증키(Decoding)> python3 scripts/publicdata/kamis_basket.py [기준일 YYYYMMDD]
기준일을 빼면 오늘(KST)부터 거꾸로 가장 최근 조사일을 찾는다.
출력: data/basket/YYYYMMDD.json (품목별 이번 조사일·1주 전·1년 전 소매가격) + 표 요약(stdout).

가격은 aT가 조사한 전국 소매 조사지점 값의 단순평균이다(본지 계산).
같은 품종·등급·단위끼리만 비교하고, 비교 시점에 같은 품종 값이 없으면 비교하지 않는다.
키는 저장소에 넣지 않는다(환경변수로만).
"""
import datetime as dt, json, os, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

API = "https://apis.data.go.kr/B552845/perDay/price"
SOURCE_URL = "https://www.data.go.kr/data/15156057/openapi.do"

# (표시명, 부류, 품목, 품종명 또는 None=그날 가장 많이 조사된 품종, 등급명, 단위 설명)
BASKET = [
    ("쌀",       "100", "111",  "20kg",        "상품", None),
    ("감자",     "100", "152",  "수미(노지)",   "상품", None),
    ("배추",     "200", "211",  None,          "상품", None),
    ("무",       "200", "231",  None,          "상품", None),
    ("양파",     "200", "245",  "양파",        "상품", None),
    ("대파",     "200", "246",  "대파",        "상품", None),
    ("당근",     "200", "232",  "무세척(국산)", "상품", None),
    ("깐마늘",   "200", "258",  "깐마늘(국산)", "상품", None),
    ("토마토",   "200", "225",  "토마토",      "상품", None),
    ("사과",     "400", "411",  "후지",        "상품", None),
    ("배",       "400", "412",  "신고",        "상품", None),
    ("감귤",     "400", "415",  "노지",        "M과",  None),
    ("한우 등심", "500", "4301", "등심",        "1등급", None),
    ("돼지 삼겹살", "500", "4304", "삼겹살",    "삼겹살", None),
    ("닭(육계)", "500", "9901", "육계(kg)",    "육계(kg)", None),
    ("달걀",     "500", "9903", "XL30구",      "일반란", None),
    ("고등어",   "600", "611",  None,          None,   None),
]

KST = dt.timezone(dt.timedelta(hours=9))


def call(ctgry, item, ymd, key):
    p = {"serviceKey": key, "pageNo": 1, "numOfRows": 1000, "returnType": "JSON",
         "cond[exmn_ymd::GTE]": ymd, "cond[exmn_ymd::LTE]": ymd,
         "cond[ctgry_cd::EQ]": ctgry, "cond[item_cd::EQ]": item}
    url = API + "?" + urllib.parse.urlencode(p)
    last = None
    for i in range(10):  # 클라우드 프록시가 가끔 연결을 끊는다
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                body = json.load(r)["response"]["body"]
            items = body["items"]["item"] if body.get("items") else []
            return items if isinstance(items, list) else [items]
        except Exception as e:  # noqa
            last = e
            time.sleep(3 + i * 3)
    raise RuntimeError(f"API 실패 {ctgry}/{item}/{ymd}: {last}")


def retail(rows, vrty, grd):
    rows = [r for r in rows if r.get("se_nm") == "소매"]
    if grd:
        rows = [r for r in rows if r.get("grd_nm") == grd]
    if not rows:
        return None
    if vrty is None:  # 가장 많이 조사된 품종
        cnt = {}
        for r in rows:
            cnt[r["vrty_nm"]] = cnt.get(r["vrty_nm"], 0) + 1
        vrty = max(cnt, key=cnt.get)
    rows = [r for r in rows if r.get("vrty_nm") == vrty]
    if not rows:
        return None
    unit = rows[0]["unit_sz"] + (rows[0]["unit"] if not rows[0]["unit_sz"].endswith(rows[0]["unit"]) else "")
    rows = [r for r in rows if (r["unit_sz"], r["unit"]) == (rows[0]["unit_sz"], rows[0]["unit"])]
    prices = [int(float(r["exmn_dd_prc"])) for r in rows if r.get("exmn_dd_prc")]
    if not prices:
        return None
    return {"item_nm": rows[0]["item_nm"], "vrty": vrty, "grd": rows[0]["grd_nm"], "unit": unit,
            "n": len(prices), "avg": round(sum(prices) / len(prices))}


def find_day(target, key, back=6):
    """target(포함)부터 거꾸로 쌀 소매가가 있는 가장 가까운 조사일."""
    d = target
    for _ in range(back + 1):
        ymd = d.strftime("%Y%m%d")
        if retail(call("100", "111", ymd, key), "20kg", "상품"):
            return d
        d -= dt.timedelta(days=1)
    return None


def pct(a, b):
    return None if not a or not b else round((a - b) / b * 100, 1)


def main():
    key = os.environ.get("DATA_GO_KR_KEY")
    if not key:
        sys.exit("DATA_GO_KR_KEY 환경변수가 없습니다.")
    base = dt.datetime.strptime(sys.argv[1], "%Y%m%d").date() if len(sys.argv) > 1 else dt.datetime.now(KST).date()
    print("조사일 찾는 중…", flush=True)
    d0 = find_day(base, key)
    if not d0:
        sys.exit("최근 7일 안에 조사 자료가 없습니다.")
    d1 = find_day(d0 - dt.timedelta(days=7), key)
    d2 = find_day(d0 - dt.timedelta(days=364), key)  # 364일 = 같은 요일
    out = {"source": "한국농수산식품유통공사(aT) 일별 도·소매 가격정보", "source_url": SOURCE_URL,
           "method": "aT 전국 소매 조사지점 가격 단순평균(본지 계산), 같은 품종·등급·단위끼리 비교",
           "date": d0.isoformat(), "week_ago": d1 and d1.isoformat(), "year_ago": d2 and d2.isoformat(), "items": []}
    def one(spec):
        name, c, i, vrty, grd, _ = spec
        try:
            cur = retail(call(c, i, d0.strftime("%Y%m%d"), key), vrty, grd)
        except RuntimeError as e:
            return {"name": name, "missing": True, "error": str(e)}
        if not cur:
            return {"name": name, "missing": True}
        def past(d):
            try:
                return d and retail(call(c, i, d.strftime("%Y%m%d"), key), cur["vrty"], cur["grd"])
            except RuntimeError:
                return None  # 비교 불가로 둔다
        wk, yr = past(d1), past(d2)
        wk = wk if wk and wk["unit"] == cur["unit"] else None
        yr = yr if yr and yr["unit"] == cur["unit"] else None
        print("  ·", name, "완료", flush=True)
        return {"name": name, **cur,
                "week_ago": wk and wk["avg"], "wow_pct": pct(cur["avg"], wk and wk["avg"]),
                "year_ago": yr and yr["avg"], "yoy_pct": pct(cur["avg"], yr and yr["avg"])}
    with ThreadPoolExecutor(max_workers=4) as ex:
        out["items"] = list(ex.map(one, BASKET))
    os.makedirs("data/basket", exist_ok=True)
    path = f"data/basket/{d0.strftime('%Y%m%d')}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"조사일 {d0} (1주 전 {d1}, 1년 전 {d2}) → {path}")
    for x in out["items"]:
        if x.get("missing"):
            print(f"  {x['name']}: 자료 없음"); continue
        print(f"  {x['name']} {x['vrty']}/{x['grd']} {x['unit']} {x['avg']:,}원 (n={x['n']})"
              f"  1주 {x['wow_pct']}%  1년 {x['yoy_pct']}%")


if __name__ == "__main__":
    main()
