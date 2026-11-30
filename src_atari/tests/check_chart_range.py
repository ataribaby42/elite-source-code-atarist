"""Validate native chart pixels against independent analytic fuel-range geometry."""
from pathlib import Path
import json, math, struct, sys
from PIL import Image
from native_chart_range import CASES, MARKERS

def decode(data, amiga):
    assert len(data)==32000
    result=[]
    for y in range(200):
        for x in range(320):
            if amiga:
                colour=sum(((data[y*160+p*40+x//8]>>(7-x%8))&1)<<p for p in range(4))
            else:
                base=y*160+(x//16)*8
                colour=sum(((data[base+p*2+(x%16)//8]>>(7-x%8))&1)<<p for p in range(4))
            result.append(colour)
    return result

def verify(root,folder):
    amiga=root.name=='src_amiga'
    read=lambda label:decode((folder/(label+('.bin' if amiga else '.screen'))).read_bytes(),amiga)
    markers=set(MARKERS)
    reports=[]
    for index,case in enumerate(CASES):
        pixels=read(f'snap_range_{index:02d}')
        mode=case['mode'];fuel=case['fuel'];ox,oy=case['origin'];wx,wy=case['window']
        if mode=='local':
            sx=sy=153/40
            cx=159+math.trunc((ox-wx)*sx);cy=92+math.trunc((oy-wy)*sy)
        else:
            sx=319/255;sy=153/127
            cx=math.floor(ox*sx);cy=16+math.floor(oy*sy)
        radius=math.sqrt((fuel//4+1)**2-1)
        ink=15 if mode=='local' else 6
        drawn=set()
        for y in range(200):
            for x in range(320):
                colour=pixels[y*320+x]
                if (x,y) in markers:
                    assert colour==7,('marker overwritten',index,x,y,colour)
                elif colour:
                    assert colour==ink,(index,'wrong ink',x,y,colour)
                    assert 0<=x<=319 and 16<=y<=169,('outside chart',index,x,y)
                    drawn.add((x,y))
        if radius==0:
            assert drawn==({(cx,cy)}-markers if 0<=cx<=319 and 16<=cy<=169 else set())
            reports.append(dict(case=index,pixels=len(drawn),max_error=0))
            continue
        errors=[abs(math.hypot((x-cx)/sx,(y-cy)/sy)-radius)*max(sx,sy) for x,y in drawn]
        assert max(errors,default=0)<=1.25,(index,'outline departed from actual reach',max(errors))
        # Every visible ideal arc sample must have a nearby outline/background dot.
        for step in range(1440):
            angle=step*math.tau/1440
            x=cx+radius*sx*math.cos(angle);y=cy+radius*sy*math.sin(angle)
            if 0.5<=x<=318.5 and 16.5<=y<=168.5:
                ix,iy=round(x),round(y)
                assert any((xx,yy) in drawn or (xx,yy) in markers for xx in range(ix-1,ix+2) for yy in range(iy-1,iy+2)),(index,'missing visible arc',x,y)
        reports.append(dict(case=index,pixels=len(drawn),max_error=round(max(errors,default=0),4)))
    words=struct.unpack_from('>16H',(root/'assets/TEXTSCR.PC1').read_bytes(),2)
    palette=[tuple(round(((w>>shift)&7)*255/7) for shift in (8,4,0)) for w in words]
    for label in ('snap_galactic_lave','snap_local_zaonce','snap_local_lave','snap_range_28','snap_range_29','snap_range_30','snap_range_31'):
        pixels=read(label)
        image=Image.new('RGB',(320,200))
        image.putdata([palette[v] for v in pixels])
        image.resize((640,400),Image.Resampling.NEAREST).save(folder/(label+'.png'))
    (folder/'pixel-verification.json').write_text(json.dumps(dict(passed=True,cases=reports,
        checks=['real jump-distance geometry','all visible arc samples','partial and fully offscreen centres','viewport clipping','preserved existing pixels','witch-space origin']),indent=2))
    print(root.name,folder.parent.name,len(reports),'native screen captures: geometry, coverage, clipping and labels PASS')

if __name__=='__main__':
    root=Path(__file__).resolve().parents[1]
    verify(root,Path(sys.argv[1]).resolve())
