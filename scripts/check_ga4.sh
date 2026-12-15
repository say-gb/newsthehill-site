#!/usr/bin/env bash
# GA4 측정 태그 삽입 검사. 빌드한 뒤 통과 조건을 확인한다.
# 주의: 공식 조각 하나에 측정 ID가 2번 나온다(로더 src 1 + config 1). 그래서 태그가 한 번 들어간 페이지에서
#       ID 문자열은 2번 세어진다. 여기서는 태그 블록('<!-- Google tag (gtag.js) -->') 수, 로더 수, 설정 수로 잰다.
# 공통 페이지 수는 기사가 늘면 바뀐다. 요청서 작성 때(redesign 1e3904b)는 364개였고,
# 2026-12-15 08:59 자동 게시(e6475e2) 뒤 366개다. 그래서 고정 숫자 대신 "모두"를 확인한다.
# 기대: 공통 페이지 모두 블록 1·로더 1·설정 1 / 404 블록 1·로더 1·설정 1 / 옛 섹션 이동 페이지 5개 각 ID 0회 /
#       build.py 안 ID 2회 / 소스에서 ID가 있는 파일은 build.py 하나 / ID가 들어간 dist HTML = 공통 페이지 수 + 1.
set -u
cd "$(dirname "$0")/.."
ID="G-5TNZ""49978M"  # 소스 검사(ID가 있는 파일은 build.py 하나)에 이 검사 스크립트가 걸리지 않게 나눠 적는다
BLK='<!-- Google tag (gtag.js) -->'
fail=0
ok()  { echo "PASS $*"; }
bad() { echo "FAIL $*"; fail=1; }

python3 build.py >/dev/null || { echo "FAIL build"; exit 1; }

counts() {  # $1 = file: "block loader config id"
  echo "$(grep -oF "$BLK" "$1" | wc -l) $(grep -o "gtag/js?id=$ID" "$1" | wc -l) $(grep -o "gtag('config', '$ID')" "$1" | wc -l) $(grep -o "$ID" "$1" | wc -l)"
}

T=$(grep -rl 'id="today"' dist --include='*.html' | wc -l)
lc=$(for f in $(grep -rl 'id="today"' dist --include='*.html'); do counts "$f"; done | sort | uniq -c | sed 's/^ *//; s/  */ /g' | tr '\n' ';' | sed 's/;$//')
[ "$T" -gt 0 ] && [ "$lc" = "$T 1 1 1 2" ] && ok "common pages: total=$T counts(block loader config id)=$lc" || bad "common pages: total=$T counts=$lc (expect "$T 1 1 1 2")"

c4=$(counts dist/404.html)
[ "$c4" = "1 1 1 2" ] && ok "404 counts(block loader config id): $c4" || bad "404 counts: $c4 (expect 1 1 1 2)"
if awk -v b="$BLK" 'index($0,b){g=NR} /<\/head>/{h=NR; exit} END{exit !(g && h && g<h)}' dist/404.html; then ok "404: tag before </head>"; else bad "404: tag not before </head>"; fi
if awk -v b="$BLK" 'index($0,b){g=NR} /<\/head>/{h=NR; exit} END{exit !(g && h && g<h)}' dist/index.html; then ok "index: tag before </head>"; else bad "index: tag not before </head>"; fi

for s in distribution market editorial column people; do
  f=dist/section/$s/index.html
  c=$(grep -o "$ID" "$f" | wc -l)
  [ "$c" = 0 ] && ok "redirect $s: $c" || bad "redirect $s: $c (expect 0)"
done

c=$(grep -o "$ID" build.py | wc -l)
[ "$c" = 2 ] && ok "build.py count: $c" || bad "build.py count: $c (expect 2)"
src=$(grep -rl "$ID" --exclude-dir=dist --exclude-dir=.git --exclude-dir=__pycache__ . | sed 's|^\./||' | sort | tr '\n' ' ' | sed 's/ $//')
[ "$src" = "build.py" ] && ok "source files: $src" || bad "source files: $src (expect build.py)"

n=$(grep -rl "$ID" dist --include='*.html' | wc -l)
[ "$n" = $((T+1)) ] && ok "dist files with ID: $n (= common $T + 404)" || bad "dist files with ID: $n (expect $((T+1)))"

[ "$fail" = 0 ] && echo "ALL PASS" || echo "SOME FAIL"
exit $fail
