from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from pathlib import Path
import sys
font=TTFont('dist/assets/bold.woff')
glyphs=font.getGlyphSet()
sym=Path('dist/assets/mark.svg').read_text().split('>',1)[1].split('</svg>')[0]
x=72
paths=''
scale=50/font['head'].unitsPerEm
for letter,k in zip('Feltarc',[-3,-2,-1,-1.7,-2,-2.5,0]):
    g=glyphs[font.getBestCmap()[ord(letter)]]
    pen=SVGPathPen(glyphs)
    g.draw(pen)
    paths+=f'<path transform="translate({x:.3f} 50) scale({scale} -{scale})" d="{pen.getCommands()}"/>'
    x+=g.width*scale+k
for name,color,b in [('logo','#f5f7f8','#72f3cc'),('ink','#060809','#060809')]:
    Path(f'brand/{name}.svg').write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {int(x+2)} 64"><g fill="{b}">{sym}</g><g fill="{color}">{paths}</g></svg>')
Path('brand/mark-ink.svg').write_text(Path('dist/assets/mark.svg').read_text().replace('#72f3cc','#060809'))
Path('brand/mark-white.svg').write_text(Path('dist/assets/mark.svg').read_text().replace('#72f3cc','#ffffff'))
