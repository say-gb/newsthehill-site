# 뉴스와이어 기사 페이지 HTML에서 제목·배포일·배포처·사진 경로·본문을 뽑는다.
# 사용: python3 -I tools/newswire/extract.py page1.html [page2.html ...]
# 사진 원본: https://file.newswire.co.kr/data/datafile2/data/<IMGS 경로>
import re,html,sys
for f in sys.argv[1:]:
    s=open(f,encoding='utf-8',errors='ignore').read()
    t=re.search(r'<title>(.*?)</title>',s,re.S).group(1)
    i=s.find('<section class="article_column">'); j=s.find('</section>',i)
    body=s[i:j]
    imgs=re.findall(r'thumb_640/([^"]+)" class="pic_\d+" alt="([^"]*)"',body)
    body=re.sub(r'<div class="images_column.*?</div>\s*</div>\s*</div>\s*</div>','',body,flags=re.S)
    body=re.sub(r'<br\s*/?>','\n',body); body=re.sub(r'</p>|</h\d>|</li>','\n',body); body=re.sub(r'<[^>]+>','',body)
    body='\n'.join(l.strip() for l in html.unescape(body).split('\n') if l.strip())
    sub=re.findall(r'<h3[^>]*class="[^"]*sub[^"]*"[^>]*>(.*?)</h3>',s,re.S)
    date=re.search(r'"datePublished":"([^"]+)"',s); auth=re.search(r'"author":\{"@type":"Organization","name":"([^"]+)"',s)
    print('=====',f,html.unescape(t).replace(' - 뉴스와이어',''),'|',date.group(1)[:16] if date else '','|',auth.group(1) if auth else '')
    print('IMGS',[(a,html.unescape(b)) for a,b in imgs])
    print(body[:4000]); print()
