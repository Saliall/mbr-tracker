from pathlib import Path
import re,sys,html
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether
root=Path(sys.argv[1]); target=Path(sys.argv[2]); summary=Path(sys.argv[3])
for nm,fn in [('DV','DejaVuSans.ttf'),('DVB','DejaVuSans-Bold.ttf'),('DVI','DejaVuSans-Oblique.ttf'),('DVM','DejaVuSansMono.ttf')]:
 pdfmetrics.registerFont(TTFont(nm,'/usr/share/fonts/truetype/dejavu/'+fn))
pdfmetrics.registerFontFamily('DV',normal='DV',bold='DVB',italic='DVI',boldItalic='DVB')
navy='#102740'; teal='#007C83'; ink='#23374A'; steel='#5D7186'; light='#E6EEF2'
def S(name,**kw):
 d=dict(fontName='DV',fontSize=9.4,leading=14,textColor=colors.HexColor(ink),spaceAfter=5,allowWidows=0,allowOrphans=0)
 d.update(kw);return ParagraphStyle(name,**d)
styles={'body':S('body'),'small':S('small',fontSize=8.2,leading=12),'title':S('title',fontName='DVB',fontSize=25,leading=31,textColor=colors.HexColor(navy),spaceAfter=11),
'h1':S('h1',fontName='DVB',fontSize=18,leading=23,textColor=colors.HexColor(navy),spaceAfter=10,spaceBefore=5,keepWithNext=True),
'h2':S('h2',fontName='DVB',fontSize=13,leading=18,textColor=colors.HexColor(teal),spaceBefore=11,spaceAfter=6,keepWithNext=True),
'h3':S('h3',fontName='DVB',fontSize=10.6,leading=15,spaceBefore=8,spaceAfter=4,keepWithNext=True),
'bullet':S('bullet',leftIndent=12,firstLineIndent=-9),
'cell':S('cell',fontSize=8.5,leading=11.6,spaceAfter=0,allowWidows=1,allowOrphans=1),
'headcell':S('headcell',fontSize=8.3,leading=11.5,fontName='DVB',textColor=colors.white,spaceAfter=0,allowWidows=1,allowOrphans=1),
'code':S('code',fontName='DVM',fontSize=7.6,leading=11,backColor=colors.HexColor('#F2F6F8'),borderPadding=5,spaceAfter=6,allowWidows=1,allowOrphans=1),
'kicker':S('kicker',fontName='DVB',fontSize=10,leading=15,textColor=colors.HexColor(teal),spaceAfter=8)}
def fmt(s):
 # tokenize protected markdown links/code first, then emphasis.
 stash=[]
 def save(x):
  stash.append(x);return f'ZPH{len(stash)-1}Z'
 s=re.sub(r'\x60([^\x60]+)\x60',lambda m:save('<font face="DVM" size="8">'+html.escape(m.group(1))+'</font>'),s)
 s=re.sub(r'\[([^\]]+)\]\(([^)]+)\)',lambda m:save('<a color="#007C83" href="'+html.escape(m.group(2),quote=True)+'">'+html.escape(m.group(1))+'</a>') if m.group(2).startswith(('http://','https://')) else save(html.escape(m.group(1))+' <font color="#5D7186">('+html.escape(m.group(2))+')</font>'),s)
 s=html.escape(s)
 s=re.sub(r'\*\*(.+?)\*\*',r'<b>\1</b>',s)
 s=re.sub(r'(?<!\*)\*([^*]+)\*(?!\*)',r'<i>\1</i>',s)
 for i,v in enumerate(stash):s=s.replace(f'ZPH{i}Z',v)
 return s
story=[]
def para(txt,st='body'):
 if txt.strip():story.append(Paragraph(fmt(txt),styles[st]))
def table(lines):
 arr=[x.strip().strip('|').split('|') for x in lines]
 if len(arr)>1 and all(re.fullmatch(r'[:\-\s]+',x) for x in arr[1]):arr.pop(1)
 n=len(arr[0]);arr=[x+['']*(n-len(x)) if len(x)<n else x[:n-1]+[' | '.join(x[n-1:])] for x in arr]
 if n==2:weights=[.34,.66]
 elif n==3:weights=[.23,.38,.39]
 elif n==4:weights=[.20,.26,.26,.28]
 else:
  w=[min(95,max(12,sum(len(r[i]) for r in arr)/len(arr))) for i in range(n)];weights=[v/sum(w) for v in w]
 width=A4[0]-84
 rows=[[Paragraph(fmt(t.strip()),styles['headcell' if j==0 else 'cell']) for t in r] for j,r in enumerate(arr)]
 t=Table(rows,colWidths=[width*v for v in weights],repeatRows=1,hAlign='LEFT',splitByRow=1)
 t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor(navy)),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#F1F6F8')]),('LINEBELOW',(0,0),(-1,0),1,colors.HexColor(teal)),('LINEBELOW',(0,1),(-1,-1),.3,colors.HexColor(light))]))
 story.extend([t,Spacer(1,8)])
def render(txt):
 lines=txt.splitlines();i=0;pending=[]
 def flush():
  if pending:para(' '.join(pending));pending.clear()
 while i<len(lines):
  x=lines[i].rstrip()
  if not x.strip():flush();i+=1;continue
  if x.startswith('~~~') or x.startswith('```'):
   flush();i+=1
   while i<len(lines) and not lines[i].startswith(('~~~','```')):
    para(lines[i] or ' ', 'code');i+=1
   i+=1;continue
  if x.lstrip().startswith('|'):
   flush();t=[]
   while i<len(lines) and lines[i].lstrip().startswith('|'):t.append(lines[i]);i+=1
   table(t);continue
  m=re.match(r'^(#{1,6})\s+(.+)$',x)
  if m:
   flush()
   if m[2]=='Итоговая проверка Windows и выдача':story.append(PageBreak())
   para(m[2], 'h1' if len(m[1])==1 else 'h2' if len(m[1])==2 else 'h3');i+=1;continue
  m=re.match(r'^\s*[-*]\s+(.+)$',x)
  if m:flush();para('• '+m[1],'bullet');i+=1;continue
  if re.match(r'^\d+\.\s+',x):flush();para(x,'bullet');i+=1;continue
  pending.append(x);i+=1
 flush()
def section(number,title,files):
 story.append(PageBreak());para(f'НАПРАВЛЕНИЕ {number} / 06','kicker');para(title,'h1')
 for i,fn in enumerate(files):
  if i:para('Перекрёстная проверка' if 'CROSS_REVIEW' in fn else 'Дополнительные подтверждения','h2')
  render((root/fn).read_text())
def page(c,doc):
 c.setTitle('MBR Tracker — независимый аудит аналитики')
 c.setAuthor('Dot — команда из шести Astra 6.2 Ultra')
 c.setFillColor(colors.HexColor(teal));c.rect(0,A4[1]-7,A4[0],7,fill=1,stroke=0)
 c.setFillColor(colors.HexColor(steel));c.setFont('DV',8);c.drawString(42,27,'MBR TRACKER   /   AUDIT II   /   25.12.2026')
 c.drawRightString(A4[0]-42,27,str(doc.page));c.setStrokeColor(colors.HexColor(light));c.line(42,40,A4[0]-42,40)
para('MBR TRACKER   /   VERIFICATION II','kicker')
para('Углублённая верификация аналитики. Этап II','title')
para('Результаты шести независимых направлений, взаимная критическая проверка и решение о приёмке. Экспериментальная версия 0.3.0-beta.1-audit.2.','body')
story.append(Spacer(1,7));render(summary.read_text())
section('01','Покерная предметная логика',['audit2/poker/SEMANTICS.md','audit2/poker/GATE.md','audit2/poker/CROSS_REVIEW.md'])
section('02','Математическая верификация',['audit2/math/REPORT.md','audit2/math/CROSS_REVIEW.md'])
section('03','Фильтры и точные выборки',['audit2/filters/REPORT.md','audit2/filters/SPEC.md','audit2/filters/CROSS_REVIEW.md'])
section('04','Закрытие пробелов покрытия',['audit2/gaps/REPORT.md','audit2/gaps/SPEC.md','audit2/gaps/CROSS_REVIEW.md'])
section('05','Пользовательские сценарии и нагрузка',['audit2/ux/REPORT.md','audit2/ux/CROSS_REVIEW.md'])
section('06','Независимая ревизия и итоговая приёмка',['audit2/qa/METHOD_REVIEW.md','audit2/qa/CROSS_REVIEW.md','audit2/qa/FINAL.md','audit2/coordinator/GATE.md'])
target.parent.mkdir(parents=True,exist_ok=True)
doc=SimpleDocTemplate(str(target),pagesize=A4,leftMargin=42,rightMargin=42,topMargin=35,bottomMargin=50,title='MBR Tracker — независимый аудит аналитики')
doc.build(story,onFirstPage=page,onLaterPages=page)
print(target)
