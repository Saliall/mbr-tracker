"""Bundle local assets into a file://-compatible HTML. Run from website/."""
from pathlib import Path
import base64, mimetypes, re, sys
root=Path('dist')
html=(root/'index.html').read_text()
def asset(path):
    raw=(root/path).read_bytes()
    mime=mimetypes.guess_type(path)[0] or 'application/octet-stream'
    return 'data:'+mime+';base64,'+base64.b64encode(raw).decode('ascii')
def css(match):
    css=(root/match[1]).read_text()
    return '<style>'+re.sub(r'url\((assets/[^)]+)\)',lambda m:'url('+asset(m[1])+')',css)+'</style>'
html=re.sub(r'<link rel="stylesheet" href="([^"]+)">',css,html)
scripts=re.findall(r'<script defer src="([^"]+)"></script>',html)
html=re.sub(r'<script defer src="([^"]+)"></script>','',html)
html=html.replace('</body>','\n'.join('<script>\n'+(root/f).read_text()+'\n</script>' for f in scripts)+'\n</body>')
for p in ['assets/mark.svg','assets/prism.webp','assets/favicon.svg']:
    html=html.replace(p,asset(p))
html=html.replace('</head>','<!--\n'+(root/'assets/OFL.txt').read_text().replace('--','—')+'\n-->\n</head>')
assert 'assets/' not in html and len(scripts)==6
target=Path(sys.argv[1]) if len(sys.argv)>1 else Path('Feltarc.html')
target.write_text(html,encoding='utf-8')
print(target,target.stat().st_size)
