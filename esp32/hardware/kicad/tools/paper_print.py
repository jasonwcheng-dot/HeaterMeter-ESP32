#!/usr/bin/env python3
"""Makes the 1:1 paper print for checking real parts against the board.
  1. with KiCad's python:  paper_print.py dump heatermeter-daughter.kicad_pcb geo.json
  2. with reportlab:       paper_print.py draw geo.json ../fabrication/paper-check-print.pdf
"""
import json, sys

def dump(board, out):
    import pcbnew
    b = pcbnew.LoadBoard(board); mm = pcbnew.ToMM; E = pcbnew.FromMM(.005)
    def pts(ps):
        return [[[mm(ps.Outline(i).CPoint(j).x), mm(ps.Outline(i).CPoint(j).y)] for j in range(ps.Outline(i).PointCount())] for i in range(ps.OutlineCount())]
    def shape(g):
        ps = pcbnew.SHAPE_POLY_SET(); g.TransformShapeToPolygon(ps, g.GetLayer(), 0, E, pcbnew.ERROR_INSIDE); return pts(ps)
    fps = []
    for f in b.GetFootprints():
        d = dict(ref=f.GetReference(), back=f.GetLayer() == pcbnew.F_Cu, pads=[], body=[])
        for p in f.Pads():
            ps = pcbnew.SHAPE_POLY_SET(); h = p.GetDrillSize()
            p.TransformShapeToPolygon(ps, pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu, 0, E, pcbnew.ERROR_INSIDE)
            d['pads'].append(dict(n=p.GetNumber(), x=mm(p.GetPosition().x), y=mm(p.GetPosition().y), drill=[mm(h.x), mm(h.y)], angle=p.GetOrientationDegrees(), smd=p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD, poly=pts(ps)))
        for g in f.GraphicalItems():
            if g.GetClass() == 'PCB_SHAPE' and b.GetLayerName(g.GetLayer()) in ('F.Fab', 'B.Fab'): d['body'] += shape(g)
        fps.append(d)
    edge = [[mm(g.GetStart().x), mm(g.GetStart().y), mm(g.GetEnd().x), mm(g.GetEnd().y)] for g in b.GetDrawings() if g.GetClass() == 'PCB_SHAPE' and b.GetLayerName(g.GetLayer()) == 'Edge.Cuts']
    json.dump(dict(fp=fps, edge=edge), open(out, 'w'))

# name on the print, its offset from the middle of the part's pads (mm on paper), text angle
FRONT = {'DS1': ('SCREEN  NHD-0216K1Z', 0, 0, 0), 'SW1': ('LEFT', 0, 0, 0), 'SW2': ('RIGHT', 0, 0, 0), 'SW3': ('UP', 0, 0, 0), 'SW4': ('DOWN', 0, 0, 0), 'D3': ('LIGHT', 0, 3.2, 0)}
BACK = {'J1': ('USB-C', 4.2, 0, 90), 'J2': ('RJ45', 4.2, 0, 90), 'J3': ('PIT', 0, 2.1, 0), 'J4': ('FOOD 1', 0, 2.1, 0), 'J5': ('FOOD 2', 0, 2.1, 0), 'J6': ('FOOD 3', 0, 2.1, 0),
        'J7': ('THERMOCOUPLE', 0, 0, 90), 'U11': ('ESP32 BOARD SOCKETS', 0, 0, 90), 'F1': ('FUSE', 0, 0, 0), 'BZ1': ('BUZZER', 3, 0, 90), 'RV1': ('RV1', -3, -1.5, 90), 'RT1': ('RT1', 0, 2.1, 0),
        'C48': ('68', 0, 1.6, 0), 'C41': ('47', 1.9, 0, 90), 'C43': ('47', 0, 2, 0), **{f'C{n}': ('330', 2.6, 0, 90) for n in (6, 12, 15, 18, 19)}, **{f'C{n}': ('330', 0, 2.6, 0) for n in (8, 9, 29)}}

PARTS = [  # part, where, part number, what should line up
    ('Screen', 'Front', 'Newhaven NHD-0216K1Z-FSW-FBW-L', '4 screw holes 75.0 x 31.0 apart. 16 pins, 2.54 apart, 38.1 end to end, 1.0 holes. Pin 1 at the left. Glass centered in the outline'),
    ('Buttons, 4', 'Front', 'E-Switch TL6300AF260QP', '4 legs 12.5 x 5.0 apart, 1.3 holes. 2 plastic pegs 9.0 apart, 1.75 holes'),
    ('Power light', 'Front', 'Kingbright WP710A10SGD', '2 legs 2.54 apart, 0.9 holes'),
    ('USB-C jack', 'Back', 'GCT USB4085-GF-A', '16 pins in two rows 1.35 apart. 0.4 holes. 4 shell legs, rows 8.65 apart, slots 0.6 wide. The factory fits it. Opening faces off the edge'),
    ('RJ45 jack', 'Back', 'Amphenol RJHSE-5380', '2 pegs 12.7 apart, 3.25 holes. 2 shield legs 16.26 apart, 1.57 holes. 8 pins, 0.89 holes'),
    ('Probe jacks, 4', 'Back', 'Same Sky MJ1-2502', '3 flat legs at 0, 4.3 and 9.5 from the one nearest the neck, slots 0.8 x 2.5. Neck points off the edge'),
    ('Thermocouple', 'Back', 'PCC-SMP-K (SparkFun PRT-13612)', '2 outer legs 15.75 apart and 2 contacts 13.72 apart, 1.78 holes. Opening faces off the edge'),
    ('ESP32 sockets', 'Back', 'Sullins PPTC221LFBN-RC, 2 pieces', '22 pins each, rows 22.86 apart, 1.0 holes. Lay the ESP32 board itself on it too'),
    ('330uF capacitor, 8', 'Back', 'Panasonic EEU-FR1V331U', '2 legs 5.0 apart, 1.0 holes. Body 10 across'),
    ('68uF capacitor', 'Back', 'Panasonic EEU-FR1V680', '2 legs 2.5 apart, 0.8 holes'),
    ('47uF capacitor, 2', 'Back', 'Panasonic EEU-FR1H470', '2 legs 2.5 apart, 0.8 holes'),
    ('Fuse clips, 2', 'Back', 'Littelfuse 01110501Z', '2 legs 5.0 apart in each, 1.05 holes. A 5 x 20 fuse should reach across both'),
    ('Buzzer', 'Back', 'TDK PS1240P02BT', '2 legs 5.0 apart, 1.0 holes'),
    ('Contrast control', 'Back', 'Bourns 3386P-1-103LF', '3 legs in a triangle 2.54 deep and 5.08 wide, 0.8 holes'),
    ('Thermistor', 'Back', 'TDK B57861S0103F040', '2 thin wire legs, formed by hand to 2.5 apart, 0.8 holes'),
]

def draw(geo, out):
    import math
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import mm
    from reportlab.platypus import Table, Paragraph
    from reportlab.lib.styles import ParagraphStyle
    G = json.load(open(geo)); W, H = letter
    c = canvas.Canvas(out, pagesize=letter, invariant=1); c.setTitle('HeaterMeter ESP32 board: 1:1 paper check')
    c.setViewerPreference('PrintScaling', 'None')
    used = {r for r in {**FRONT, **BACK}}; assert used <= {f['ref'] for f in G['fp']}
    def text(x, y, s, size=9, bold=False): c.setFont('Helvetica-Bold' if bold else 'Helvetica', size); c.drawString(x*mm, y*mm, s)
    def ruler(x, y, vert):
        c.saveState(); c.translate(x*mm, y*mm)
        if vert: c.rotate(90)
        c.setLineWidth(.15*mm); c.line(0, 0, 100*mm, 0)
        for i in range(101): c.line(i*mm, 0, i*mm, (4 if i % 10 == 0 else 2.8 if i % 5 == 0 else 1.8)*mm)
        c.setFont('Helvetica', 6.5)
        for i in range(0, 101, 10): c.drawCentredString(i*mm, 4.8*mm, str(i))
        c.restoreState()
    # instructions
    L = 20; y = 262
    text(L, y, 'Paper check: do the real parts fit the board?', 16, True)
    for i, s in enumerate(['1.  Print pages 2 and 3 at 100% ("Actual size"), one-sided. Turn off "Fit to page". Letter and A4 both work.',
              '2.  Measure both printed rulers with a real ruler. Each must be 100 mm long, within half a millimeter. If not, fix the printer setting.',
              '3.  Put the page on cardboard or foam. Press each real part onto its own outline so its legs go through the hole circles.',
              '4.  A part passes if every leg lands inside its circle without force, and its body matches the outline and the board edge.',
              '5.  Also try each leg for thickness. Paper hides a hole that is too small, so compare the leg with the hole size below.',
              '6.  If anything is off, note the part and which leg, and don\'t order boards until the board file is fixed.']): text(L, y-9-6*i, s, 9)
    st = ParagraphStyle('s', fontName='Helvetica', fontSize=7.8, leading=9.4); sb = ParagraphStyle('b', parent=st, fontName='Helvetica-Bold')
    rows = [[Paragraph(t, sb) for t in ('OK', 'Part', 'Page', 'Part number', 'What should line up (mm)')]] + [['', *[Paragraph(t, st) for t in r]] for r in PARTS]
    t = Table(rows, colWidths=[9*mm, 27*mm, 12*mm, 43*mm, 84*mm], style=[('GRID', (0, 0), (-1, -1), .3, '#999999'), ('BACKGROUND', (0, 0), (-1, 0), '#e8e8e8'), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('TOPPADDING', (0, 0), (-1, -1), 2.5), ('BOTTOMPADDING', (0, 0), (-1, -1), 3)])
    w, h = t.wrap(175*mm, 200*mm); top = (y-46)*mm; assert top-h > 15*mm; t.drawOn(c, L*mm, top-h)
    text(L, 12, 'Draft board, not built yet. The flat surface-mount parts are fitted by the factory and are not part of this check.', 8)
    c.showPage()
    # board pages. KiCad's front copper side is the back of the unit. Both pages show the screen end at the top.
    for back, names, title in ((False, FRONT, 'FRONT of the unit: screen, buttons, light'), (True, BACK, 'BACK of the unit: jacks, sockets, tall parts')):
        ox, oy = (215.9-119.5)/2, 95
        T = (lambda x, y: ((ox+159.5-x)*mm, (oy+y-40)*mm)) if back else (lambda x, y: ((ox+x-40)*mm, (oy+y-40)*mm))
        def poly(p, fill, stroke):
            q = c.beginPath(); q.moveTo(*T(*p[0])); [q.lineTo(*T(*a)) for a in p[1:]]; q.close(); c.drawPath(q, fill=fill, stroke=stroke)
        text(L, 262, title, 14, True); text(L, 256, 'Seen from the side the parts go in. Lay each part on this page from above.', 9)
        text(L, 251, 'Print at 100%. Both rulers must measure 100 mm.', 9)
        for only in (False, True):   # context first, then the parts to check
            for f in G['fp']:
                mine = f['ref'] in names
                if mine != only: continue
                if f['back'] == back:
                    c.setFillGray(0 if mine else .78)
                    for p in f['body']: poly(p, 1, 0)
                for p in f['pads']:
                    if p['smd']:
                        if back: c.setFillGray(.9); [poly(q, 1, 0) for q in p['poly']]
                        continue
                    c.setFillGray(.85 if mine else .93); [poly(q, 1, 0) for q in p['poly']]
                    x, yy = T(p['x'], p['y']); a, b = p['drill']; c.saveState(); c.translate(x, yy); c.rotate(p['angle']+180 if back else -p['angle'])
                    c.setFillGray(1); c.setStrokeGray(0 if mine else .7); c.setLineWidth(.08*mm); r = min(a, b)/2
                    c.roundRect(-a/2*mm, -b/2*mm, a*mm, b*mm, r*mm*.9999, fill=1, stroke=1); c.restoreState()
        c.setStrokeGray(0); c.setLineWidth(.2*mm); c.setLineCap(1)
        for x1, y1, x2, y2 in G['edge']: c.line(*T(x1, y1), *T(x2, y2))
        c.setLineCap(0)
        for f in G['fp']:
            if f['ref'] in names:
                s, dx, dy, ang = names[f['ref']]; P = [T(p['x'], p['y']) for p in f['pads']]
                x = (min(p[0] for p in P)+max(p[0] for p in P))/2+dx*mm; yy = (min(p[1] for p in P)+max(p[1] for p in P))/2+dy*mm
                c.saveState(); c.translate(x, yy); c.rotate(ang); c.setFillColorRGB(0, .25, .75); c.setFont('Helvetica-Bold', 6.5); c.drawCentredString(0, -2.2, s); c.restoreState()
        c.setFillGray(0); c.setStrokeGray(0)
        ruler((215.9-100)/2, 70, False); ruler(192, 105, True)
        text(L, 52, 'Black outlines and blue names: parts to check. Gray: other parts and holes, for position only.', 8)
        c.showPage()
    c.save()

if __name__ == '__main__': {'dump': dump, 'draw': draw}[sys.argv[1]](*sys.argv[2:])
