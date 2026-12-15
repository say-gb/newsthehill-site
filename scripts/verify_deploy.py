#!/usr/bin/env python3
"""뉴스더힐 배포 검증 (읽기 전용).

빌드 결과(dist/)나 배포 브랜치(main) 체크아웃, 또는 실제 사이트를 읽어서 아래를 확인한다.
파일을 쓰거나 고치지 않는다. 문제가 하나라도 있으면 종료 코드 1, 사용법 오류는 2, 모두 통과하면 0.

  1. CNAME: 파일이 있고 내용이 newsthehill.com 인지
  2. 내부 링크: <a href>, <link href>, <script src> 가 가리키는 사이트 안 파일이 있는지
  3. 이미지: <img src>, og:image 가 가리키는 파일이 있고 0바이트가 아닌지
  4. sitemap.xml: 모든 주소가 실제 페이지로 이어지는지, 기사 페이지가 모두 들어 있는지,
     원고(articles/*.md, draft 제외)의 기사가 모두 들어 있는지(--articles 를 줄 때)
  5. robots.txt 에 Sitemap 줄이 있는지
  6. 하남시민뉴스 흔적이 0건인지 (docs/migration-rules.md, docs/songpa-auto-publish.md 5절)

사용 예:
  python3 build.py && python3 scripts/verify_deploy.py --dir dist --articles articles
  git worktree add /tmp/nth-main main && python3 scripts/verify_deploy.py --dir /tmp/nth-main --articles articles
  python3 scripts/verify_deploy.py --url https://newsthehill.com --expect news-2026121500003   # 사이트에 접속되는 곳에서

검사 기준은 이 파일의 상수와 함수에 고정돼 있다. 검사가 실패하면 사이트(원고·빌드)를 고친다.
검사 기준을 바꾸는 일은 교수님 확인을 받은 뒤 별도 커밋으로 한다(CLAUDE.md 참고).
"""
import argparse
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

SITE = "https://newsthehill.com"
HOST = "newsthehill.com"
CNAME_EXPECTED = "newsthehill.com"
BANNED = ("하남시민뉴스", "hanamsiminnews")
SKIP_SCHEMES = ("mailto:", "tel:", "javascript:", "data:", "sms:")
UA = "newsthehill-verify/1.0"


class Refs(HTMLParser):
    """한 페이지에서 링크·이미지 주소를 모은다."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links, self.images = [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "link" and a.get("href") and (a.get("rel") or "") not in ("preconnect", "dns-prefetch", "canonical", "alternate"):
            self.links.append(a["href"])
        elif tag == "script" and a.get("src"):
            self.links.append(a["src"])
        elif tag in ("img", "source"):
            if a.get("src"):
                self.images.append(a["src"])
            for part in (a.get("srcset") or "").split(","):
                if part.strip():
                    self.images.append(part.strip().split()[0])
        elif tag == "meta" and (a.get("property") == "og:image" or a.get("name") == "twitter:image") and a.get("content"):
            self.images.append(a["content"])


def internal_path(ref, page_url):
    """사이트 안 주소면 '/a/b/' 같은 경로를, 바깥 주소면 None 을 돌려준다."""
    ref = ref.strip()
    if not ref or ref.startswith("#") or ref.lower().startswith(SKIP_SCHEMES):
        return None
    if ref.startswith("//"):
        ref = "https:" + ref
    parts = urlsplit(ref)
    if parts.scheme in ("http", "https"):
        if parts.hostname not in (HOST, "www." + HOST):
            return None
        path = parts.path or "/"
    elif parts.scheme:
        return None
    elif ref.startswith("/"):
        path = parts.path
    else:  # 상대 경로
        base = page_url if page_url.endswith("/") else page_url.rsplit("/", 1)[0] + "/"
        path = base + parts.path
    if not path:
        return None
    out = []  # ../ 정리
    for seg in path.split("/"):
        if seg == "..":
            if out:
                out.pop()
        elif seg != ".":
            out.append(seg)
    return unquote("/".join(out) or "/")


class DirSite:
    """dist/ 나 main 체크아웃처럼 디스크에 있는 사이트."""

    def __init__(self, root):
        self.root = Path(root)

    def file_for(self, path):
        rel = path.lstrip("/")
        p = self.root / rel
        if path.endswith("/") or rel == "":
            p = p / "index.html"
        if p.is_file():
            return p
        if (p / "index.html").is_file():
            return p / "index.html"
        return None

    def exists(self, path):
        return self.file_for(path) is not None

    def size(self, path):
        f = self.file_for(path)
        return f.stat().st_size if f else None

    def read(self, path):
        f = self.file_for(path)
        return f.read_text(encoding="utf-8", errors="replace") if f else None

    def pages(self):
        for f in sorted(self.root.rglob("*.html")):
            if ".git" in f.parts:
                continue
            rel = f.relative_to(self.root).as_posix()
            url = "/" + (rel[: -len("index.html")] if rel.endswith("index.html") else rel)
            yield url, f.read_text(encoding="utf-8", errors="replace")


class LiveSite:
    """실제 사이트(https). 같은 주소는 한 번만 요청한다."""

    def __init__(self, base, timeout=20):
        self.base = base.rstrip("/")
        self.timeout = timeout
        self.cache = {}

    def _get(self, path, body=False):
        key = (path, body)
        if key in self.cache:
            return self.cache[key]
        req = urllib.request.Request(self.base + path, headers={"User-Agent": UA}, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                data = r.read() if body else r.read(1)
                length = r.headers.get("Content-Length")
                res = (r.status, data, int(length) if length and length.isdigit() else None)
        except urllib.error.HTTPError as e:
            res = (e.code, b"", None)
        except Exception as e:  # 접속 실패는 검사 실패로 본다
            res = (f"접속 실패: {e}", b"", None)
        self.cache[key] = res
        return res

    def exists(self, path):
        return self._get(path)[0] == 200

    def size(self, path):
        st, data, length = self._get(path)
        if st != 200:
            return None
        return length if length is not None else len(data)

    def read(self, path):
        st, data, _ = self._get(path, body=True)
        return data.decode("utf-8", errors="replace") if st == 200 else None


def source_slugs(articles_dir):
    """원고 폴더에서 공개될 기사 slug 목록 (build.py load()와 같은 규칙: draft: true 제외)."""
    slugs = {}
    for f in sorted(Path(articles_dir).glob("*.md")):
        raw = f.read_text(encoding="utf-8")
        m = re.match(r"---\n(.*?)\n---\n", raw, re.S)
        if not m:
            continue
        meta = dict(re.findall(r"^(\w+):\s*(.*)$", m.group(1), re.M))
        if meta.get("draft", "").strip().lower() == "true":
            continue
        slugs[meta.get("slug", f.stem).strip()] = (meta.get("date", "")[:10], meta.get("title", "").strip())
    return slugs


def main():
    ap = argparse.ArgumentParser(description="뉴스더힐 배포 검증 (읽기 전용)")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dir", help="검사할 사이트 폴더 (dist 또는 main 체크아웃)")
    g.add_argument("--url", help="검사할 실제 사이트 주소, 예: https://newsthehill.com")
    ap.add_argument("--articles", help="원고 폴더(articles/). 주면 공개 원고가 모두 sitemap 에 있는지 본다")
    ap.add_argument("--expect", action="append", default=[], help="sitemap·페이지에 꼭 있어야 하는 기사 slug (여러 번 가능)")
    ap.add_argument("--limit", type=int, default=0, help="--url 일 때 열어 볼 페이지 수 상한(0=sitemap 전체)")
    args = ap.parse_args()

    if args.dir and not Path(args.dir).is_dir():
        print(f"폴더가 없습니다: {args.dir}", file=sys.stderr)
        return 2
    if args.articles and not Path(args.articles).is_dir():
        print(f"원고 폴더가 없습니다: {args.articles}", file=sys.stderr)
        return 2
    site = DirSite(args.dir) if args.dir else LiveSite(args.url)
    problems = {}

    def bad(kind, msg):
        problems.setdefault(kind, []).append(msg)

    # 1. CNAME (실제 사이트는 첫 화면이 그 도메인으로 열리는지로 대신한다)
    if args.dir:
        cname = Path(args.dir) / "CNAME"
        if not cname.is_file():
            bad("CNAME", "CNAME 파일이 없습니다")
        elif cname.read_text(encoding="utf-8").strip() != CNAME_EXPECTED:
            bad("CNAME", f"CNAME 내용이 {CNAME_EXPECTED!r} 가 아닙니다: {cname.read_text(encoding='utf-8')!r}")
    elif site.read("/") is None:
        bad("CNAME", f"{args.url}/ 첫 화면이 열리지 않습니다: {site._get('/', True)[0]}")

    # 5. robots.txt
    robots = site.read("/robots.txt")
    if robots is None:
        bad("robots", "robots.txt 가 없습니다")
    elif f"Sitemap: {SITE}/sitemap.xml" not in robots:
        bad("robots", "robots.txt 에 Sitemap 줄이 없습니다")

    # 4. sitemap
    sm_paths = []
    sm_text = site.read("/sitemap.xml")
    if sm_text is None:
        bad("sitemap", "sitemap.xml 이 없습니다")
    else:
        try:
            root = ET.fromstring(sm_text)
            ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
            for loc in root.findall("s:url/s:loc", ns):
                u = (loc.text or "").strip()
                p = internal_path(u, "/")
                if p is None:
                    bad("sitemap", f"사이트 밖 주소: {u}")
                else:
                    sm_paths.append(p)
        except ET.ParseError as e:
            bad("sitemap", f"sitemap.xml 을 읽지 못했습니다: {e}")
    sm_set = set(sm_paths)
    if len(sm_set) != len(sm_paths):
        bad("sitemap", f"중복 주소 {len(sm_paths) - len(sm_set)}건")
    for p in sm_paths:
        if not site.exists(p):
            bad("sitemap", f"sitemap 주소의 페이지가 없습니다: {p}")

    if args.dir:
        pages = list(site.pages())
        for url, _ in pages:
            if url.startswith("/articles/") and url.count("/") == 3 and url not in sm_set:
                bad("sitemap", f"기사 페이지가 sitemap 에 없습니다: {url}")
    else:
        targets = sm_paths[: args.limit] if args.limit else sm_paths
        pages = [(p, site.read(p) or "") for p in targets]

    if args.articles:
        src = source_slugs(args.articles)
        for slug, (date, title) in sorted(src.items(), key=lambda kv: kv[1][0], reverse=True):
            if f"/articles/{slug}/" not in sm_set:
                bad("sitemap", f"공개 원고가 sitemap 에 없습니다: {date} {slug} {title[:40]}")
    for slug in args.expect:
        if f"/articles/{slug}/" not in sm_set:
            bad("sitemap", f"지정한 기사가 sitemap 에 없습니다: {slug}")
        if not site.exists(f"/articles/{slug}/"):
            bad("링크", f"지정한 기사 페이지가 없습니다: /articles/{slug}/")

    # 2·3·6. 페이지 안 링크·이미지·금지 문자열
    checked_links, checked_imgs = {}, {}
    for url, text in pages:
        for word in BANNED:
            if word in text:
                bad("하남시민뉴스", f"{url} 에 '{word}' 가 있습니다")
        r = Refs()
        try:
            r.feed(text)
        except Exception as e:
            bad("링크", f"{url} HTML 을 읽지 못했습니다: {e}")
            continue
        for ref in r.links:
            p = internal_path(ref, url)
            if p is None:
                continue
            if p not in checked_links:
                checked_links[p] = site.exists(p)
            if not checked_links[p]:
                bad("링크", f"{url} → {ref}")
        for ref in r.images:
            p = internal_path(ref, url)
            if p is None:
                continue
            if p not in checked_imgs:
                checked_imgs[p] = site.size(p)
            sz = checked_imgs[p]
            if sz is None:
                bad("이미지", f"{url} → {ref} (파일 없음)")
            elif sz == 0:
                bad("이미지", f"{url} → {ref} (0바이트)")

    print(f"검사 대상: {args.dir or args.url}")
    print(f"페이지 {len(pages)}개, 내부 링크 {len(checked_links)}개, 이미지 {len(checked_imgs)}개, sitemap 주소 {len(sm_paths)}개")
    for kind in ["CNAME", "robots", "sitemap", "링크", "이미지", "하남시민뉴스"]:
        items = problems.get(kind, [])
        print(f"- {kind}: " + ("통과" if not items else f"실패 {len(items)}건"))
        for m in items[:30]:
            print(f"    {m}")
        if len(items) > 30:
            print(f"    … 외 {len(items) - 30}건")
    total = sum(len(v) for v in problems.values())
    print("결과: 통과" if total == 0 else f"결과: 실패 {total}건")
    return 0 if total == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
