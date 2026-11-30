"""Native range boundaries, map recentering and captured clipping/coverage checks."""
from math import isqrt

FUELS=(0,3,4,7,8,56,60,70,90,120)
CASES=[]
for mode in ('galactic','local'):
    for fuel in FUELS:
        CASES.append(dict(mode=mode,fuel=fuel,origin=(128,64),window=(128,64),witch=False))
for origin in ((0,0),(255,127),(0,64),(255,64),(128,0),(128,127)):
    CASES.append(dict(mode='galactic',fuel=70,origin=origin,window=(128,64),witch=False))
for origin,window in (((33,92),(20,86)),((33,92),(33,92)),((76,64),(128,64)),
                      ((180,64),(128,64)),((128,40),(128,64)),((128,88),(128,64)),
                      ((76,40),(128,64)),((180,88),(128,64)),((0,0),(255,127))):
    CASES.append(dict(mode='local',fuel=60,origin=origin,window=window,witch=False))
for mode in ('galactic','local'):
    CASES.append(dict(mode=mode,fuel=70,origin=(33,92),window=(20,86),witch=True))
MARKERS=[(x,y) for x in range(0,320,19) for y in range(0,200,17)]+[(319,199),(319,169),(0,169)]

def make_suite(root,s):
    source=(root/'asm/galaxy.m68').read_text()
    prefix=' include "common.def"\n include "macros.m68"\n'+source[source.index('\tq_vars galaxy'):source.index('\tq_end_vars galaxy')]+'\n'
    if root.name=='src_atari':prefix+='scr_bytes: equ 32000\n'
    call=lambda n:' jsr $'+f'{s[n]:x}\n'
    out,names=[],[]
    emit=out.append
    def case(name):
        names.append(name);emit(f' move.w #{len(names)},qa_case\n')
    def eq(value,field,size='w'):emit(f' cmp.{size} #{value},{field}\n bne fail\n')
    def shot(label):emit(f' move.l scr_base(a6),qa_frame\nsnap_{label}:\n nop\n')
    emit(' st game_frozen(a6)\n clr.w display_clock(a6)\n clr.w csr_on(a6)\n'+call('hide_cursor')+call('quiet'))
    emit(' clr.w witch_space(a6)\n move.l #$5a4a0248,gal_seed(a6)\n move.w #$b753,gal_seed+4(a6)\n')
    # Native HiRes fonts can occupy any physical pixel inside a logical dot.
    geometry=s['_geometry']
    for dy in range(geometry['zoom_y']):
        for dx in range(geometry['zoom_x']):
            case(f'Preserve occupied physical subpixel {dx},{dy} beneath a logical range dot')
            emit(' bsr qa_clear\n moveq #lgt_green,d0\n'+call('set_colour')+
                 f' move.w #{160*geometry["zoom_x"]+dx},d0\n move.w #{90*geometry["zoom_y"]+dy},d1\n'+call('plotxy')+
                 ' move.l scr_base(a6),a0\n bsr qa_hash\n movem.l d0/d1,qa_other_hash\n'
                 ' clr.w cent_x(a6)\n clr.w cent_y(a6)\n moveq #white,d0\n'+call('set_colour')+
                 ' move.w #160,d0\n move.w #90,d1\n'+call('l_circle_plot')+
                 ' move.l scr_base(a6),a0\n bsr qa_hash\n cmp.l qa_other_hash,d0\n bne fail\n'
                 ' cmp.l qa_other_hash+4,d1\n bne fail\n')
    for fuel in range(121):
        case(f'Fuel {fuel}: outline follows the exact integer jump-distance boundary')
        emit(f' move.w #{fuel},equip+fuel(a6)\n'+call('range_radius'))
        eq(isqrt((((fuel//4+1)**2)-1)<<16),'d4')
    # Real generated coordinates and real FUEL_DISTANCE, including the supplied route.
    seed=(0x5a4a,0x0248,0xb753);coords=[]
    for _ in range(256):
        coords.append((seed[1]>>8,(seed[0]>>8)*127//255))
        for _ in range(4):seed=(seed[1],seed[2],sum(seed)&65535)
    assert coords[129]==(33,92) and coords[7]==(20,86)
    for index,(x,y) in enumerate(coords):
        case(f'Zaonce to system {index}: unchanged native fuel cost and chart boundary agree')
        emit(f' move.w #129,current(a6)\n move.w #{index},req_planet(a6)\n'+call('fuel_distance'))
        eq(4*isqrt((x-33)**2+(y-92)**2),'d0')
    for index,config in enumerate(CASES):
        case('Captured '+str(config))
        emit(' bsr qa_clear\n')
        plot='ui_plot' if root.name=='src_amiga' else 'plotxy'
        emit(' moveq #lgt_green,d0\n'+call('set_colour'))
        emit(' bsr qa_markers\n')
        x,y=config['origin'];wx,wy=config['window']
        emit(f' move.w #{config["fuel"]},equip+fuel(a6)\n move.w #{int(config["witch"])},witch_space(a6)\n'
             f' move.w #{x if not config["witch"] else 7},splanet+xcoord(a6)\n'
             f' move.w #{y if not config["witch"] else 7},splanet+ycoord(a6)\n'
             f' move.w #{x},witch_x(a6)\n move.w #{y},witch_y(a6)\n'
             f' move.w #{wx},x_window(a6)\n move.w #{wy},y_window(a6)\n'
             ' move.l scr_base(a6),qa_screen\n move.l scr_base(a6),d0\n move.l flip_screen(a6),d1\n eor.l d1,d0\n move.l d0,a0\n'
             ' bsr qa_hash\n movem.l d0/d1,qa_other_hash\n'+call('g_range_circle' if config['mode']=='galactic' else 'l_range_circle'))
        eq(config['fuel'],'equip+fuel(a6)')
        emit(' move.l qa_screen,d0\n cmp.l scr_base(a6),d0\n bne fail\n'
             ' move.l flip_screen(a6),d1\n eor.l d1,d0\n move.l d0,a0\n bsr qa_hash\n'
             ' cmp.l qa_other_hash,d0\n bne fail\n cmp.l qa_other_hash+4,d1\n bne fail\n')
        shot(f'range_{index:02d}')
    emit(' clr.w witch_space(a6)\n move.w #129,current(a6)\n move.w #7,req_planet(a6)\n'
         ' move.w #60,equip+fuel(a6)\n clr.w galaxy_no(a6)\n clr.w mission(a6)\n'+call('gen_prices'))
    case('Full galactic chart: Zaonce origin with reachable Lave selected')
    emit(call('galactic_chart')+call('hide_cursor'));shot('galactic_lave')
    case('Full local chart centred on Zaonce')
    emit(' clr.w disp_type(a6)\n move.w #129,req_planet(a6)\n'+call('local_chart')+call('hide_cursor'))
    eq(129,'middle_planet(a6)');eq(159,'cent_x(a6)');eq(92,'cent_y(a6)');shot('local_zaonce')
    case('Second F6 centres on Lave but keeps the range around Zaonce')
    emit(' move.w #7,req_planet(a6)\n'+call('l_centre_cursor')+' move.w #103*zoom_x,cursor_spr+sp_xpos(a6)\n move.w #63*zoom_y,cursor_spr+sp_ypos(a6)\n'+call('local_chart')+call('hide_cursor'))
    eq(7,'middle_planet(a6)');eq(208,'cent_x(a6)');eq(114,'cent_y(a6)');eq(129,'current(a6)');eq(60,'equip+fuel(a6)')
    shot('local_lave')
    case('HOME returns the selection to the real current system')
    emit(call('home_cursor')+call('hide_cursor'));eq(129,'req_planet(a6)');eq(129,'current(a6)')
    tail="""qa_clear:
"""+(call('wait_clear') if 'wait_clear' in s else '')+""" move.l scr_base(a6),a0
 move.w #scr_bytes/4-1,d7
.clear:
 clr.l (a0)+
 dbra d7,.clear
 rts
qa_hash:
 moveq #0,d0
 moveq #0,d1
 move.w #scr_bytes/4-1,d7
.hash:
 move.l (a0)+,d2
 add.l d2,d0
 rol.l #1,d1
 eor.l d2,d1
 dbra d7,.hash
 rts
qa_case: dc.w 0
qa_frame: dc.l 0
qa_screen: dc.l 0
qa_other_hash: ds.l 2
"""
    tail+='qa_markers:\n lea qa_marker_points,a2\n move.w #'+str(len(MARKERS)-1)+',d7\n.loop:\n move.w (a2)+,d0\n move.w (a2)+,d1\n'+call('ui_plot' if root.name=='src_amiga' else 'plotxy')+' dbra d7,.loop\n rts\nqa_marker_points:\n'+''.join(f' dc.w {x},{y}\n' for x,y in MARKERS)
    return prefix,''.join(out),tail,names
