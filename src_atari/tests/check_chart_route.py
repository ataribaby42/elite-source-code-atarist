"""Check captured route pixels independently of the game renderer."""
from pathlib import Path
import json, math, struct, sys
from PIL import Image
from native_chart_route import route, points
from native_chart_route_pixels import LINES, MARKERS, VIEWS


def line_pixels(line):
    x,y,xx,yy = line
    dx,dy = abs(xx-x),-abs(yy-y)
    sx,sy = (1 if x<xx else -1),(1 if y<yy else -1)
    err = dx+dy
    result=set()
    while True:
        if 0<=x<=319 and 16<=y<=169:result.add((x,y))
        if (x,y)==(xx,yy):return result
        twice=2*err
        if twice>=dy:err+=dy;x+=sx
        if twice<=dx:err+=dx;y+=sy


def verify(root, folder):
    amiga=root.name=='src_amiga'
    report=json.loads((folder/'surface-report.json').read_text())
    g=report.get('geometry',dict(bpr=40,scr_rows=200,row_stride=160,zoom_x=1,zoom_y=1))
    zx,zy=g['zoom_x'],g['zoom_y']
    def read(label):
        data=(folder/(label+('.bin' if amiga else '.screen'))).read_bytes()
        result=[]
        for y in range(200):
            for x in range(320):
                if amiga:
                    px,py=x*zx,y*zy
                    colour=sum(((data[py*g['row_stride']+p*g['bpr']+px//8]>>(7-px%8))&1)<<p for p in range(4))
                else:
                    base=y*160+(x//16)*8
                    colour=sum(((data[base+p*2+(x%16)//8]>>(7-x%8))&1)<<p for p in range(4))
                result.append(colour)
        return result
    for i,line in enumerate(LINES):
        pixels=read(f'snap_line_{i:02d}')
        expected=line_pixels(line)-set(MARKERS)
        actual={(x,y) for y in range(200) for x in range(320) if pixels[y*320+x]==5}
        assert actual==expected,('line mismatch',i,actual^expected)
        for y in range(200):
            for x in range(320):
                assert pixels[y*320+x]==(7 if (x,y) in MARKERS else 5 if (x,y) in expected else 0),(i,x,y)
    xy=points(0);path=route(0,129,0,70)
    words=struct.unpack_from('>16H',(root/'assets/TEXTSCR.PC1').read_bytes(),2)
    palette=[tuple(round(((w>>shift)&7)*255/7) for shift in (8,4,0)) for w in words]
    views=[]
    for i,(mode,centre) in enumerate(VIEWS):
        base=read(f'snap_view_{i}_base');overlay=read(f'snap_view_{i}_overlay')
        redraw=read(f'snap_view_{i}_redraw');cleared=read(f'snap_view_{i}_cleared')
        wx,wy=xy[centre]
        def project(index):
            x,y=xy[index]
            if mode=='galactic':return x*319//255,16+y*153//127
            return 159+math.trunc((x-wx)*153/40),92+math.trunc((y-wy)*153/40)
        ink=set()
        for a,b in zip(path,path[1:]):
            ink |= line_pixels((*project(a),*project(b)))
        expected=base.copy()
        for x,y in ink:
            if not expected[y*320+x]:expected[y*320+x]=5
        assert overlay==expected,('incorrect overlay',mode,centre,[(n%320,n//320,a,b) for n,(a,b) in enumerate(zip(overlay,expected)) if a!=b][:12])
        assert redraw==overlay,('repaint differs',mode,centre)
        assert cleared==base,('stale route pixels after clearing',mode,centre)
        assert read(f'snap_view_{i}_researched')==overlay,('next K did not recreate route',mode,centre)
        selected=read(f'snap_view_{i}_selected_base')
        for x,y in ink:
            if not selected[y*320+x]:selected[y*320+x]=5
        assert read(f'snap_view_{i}_selected_overlay')==selected,('selection changed the planned route',mode,centre)
        added=sum(a!=b for a,b in zip(base,overlay))
        views.append(dict(mode=mode,centre=centre,new_yellow_pixels=added))
        im=Image.new('RGB',(320,200));im.putdata([palette[c] for c in overlay])
        im.resize((960,600),Image.Resampling.NEAREST).save(folder/f'route-{mode}-{centre}.png')
    assert views[0]['new_yellow_pixels']>50 and views[1]['new_yellow_pixels']>20
    result=dict(passed=True,clipped_line_cases=len(LINES),full_chart_cases=len(VIEWS),views=views,
                checks=['exact yellow path','all octants and zero-length segments','viewport clipping',
                        'existing stars, labels and range circle preserved','repaint parity','complete route removal'])
    (folder/'pixel-verification.json').write_text(json.dumps(result,indent=2))
    print(root.name,'route pixels PASS:',len(LINES),'segments,',len(VIEWS),'chart views')


if __name__=='__main__':
    verify(Path(__file__).resolve().parents[1],Path(sys.argv[1]).resolve())
