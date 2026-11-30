"""Real D-key dispatch, chart coordinates and navigation regressions."""
from math import trunc
from native_special_cargo import galaxy, worlds


def make_suite(root, s):
    prefix=' include "common.def"\n include "macros.m68"\n'
    for module in ('galaxy','bios'):
        src=(root/'asm'/f'{module}.m68').read_text()
        prefix+=src[src.index('\tq_vars '+module):src.index('\tq_end_vars '+module)]+'\n'
    if root.name=='src_atari':
        prefix+='zoom_x: equ 1\nzoom_y: equ 1\n'
    out,names,tables=[],[],[]
    emit=out.append
    call=lambda n:' jsr $'+f'{s[n]:x}\n'
    def eq(v,f,size='w'):emit(f' cmp.{size} #{v},{f}\n bne fail\n')
    def case(name):
        names.append(name);emit(f' move.w #{len(names)},qa_case\n')
    def key(code):emit(f' move.w #{code},d0\n bsr dk_key\n')
    def cursor(x,y,local=False):
        emit(call('hide_cursor')+f' move.w #({x}-{7 if local else 10})*zoom_x,cursor_spr+sp_xpos(a6)\n'
             f' move.w #({y}-{7 if local else 8})*zoom_y,cursor_spr+sp_ypos(a6)\n'+call('restore_cursor'))
    def seed(number):
        a,b,c=galaxy(number)
        emit(f' move.l #{(a<<16)|b},gal_seed(a6)\n move.w #{c},gal_seed+4(a6)\n'
             f' move.w #{number},galaxy_no(a6)\n move.w #129,current(a6)\n'
             ' move.w #129,req_planet(a6)\n clr.w disp_type(a6)\n'+call('gen_prices'))
    def points(number):
        return [(w[1]>>8,(w[0]>>8)*127//255) for w in worlds(number)]
    def projected(xy):
        return xy[0]*319//255,16+xy[1]*153//127
    def nearest(x,y,coords):
        gx=max(0,x)*255//319;gy=max(0,y-16)*127//153
        return min(range(256),key=lambda i:(coords[i][0]-gx)**2+(coords[i][1]-gy)**2)
    def table(label,rows,local=False):
        tables.append(label+':\n'+''.join(' dc.w '+','.join(map(str,row))+'\n' for row in rows))
        emit(f' lea {label},a0\n move.l a0,dk_ptr\n move.w #{len(rows)},dk_left\n'
             f' move.w #{7 if local else 10},dk_hot_x\n move.w #{7 if local else 8},dk_hot_y\n'
             f' move.w #{"disp_local" if local else "disp_galactic"},dk_display\n bsr dk_cases\n')
    emit(' st game_frozen(a6)\n clr.w display_clock(a6)\n clr.w csr_on(a6)\n'+call('hide_cursor')+call('quiet')+
         ' clr.w witch_space(a6)\n clr.w mission(a6)\n clr.w count_down(a6)\n'
         ' clr.w cockpit_on(a6)\n clr.w controls_locked(a6)\n clr.w jettison_pending(a6)\n'
         ' clr.w check_key(a6)\n move.w #60,equip+fuel(a6)\n')

    case('Regression: F6 at Zaonce, F5, then actual D at Lave selects Lave on the galactic chart')
    seed(0);key(133);key(132)
    x,y=projected(points(0)[7]);cursor(x,y);key(ord('D'))
    eq(7,'req_planet(a6)');eq('disp_galactic','disp_type(a6)')

    for number in range(8):
        seed(number);key(133);key(132)
        coords=points(number)
        samples=[(0,16),(319,16),(0,169),(319,169),(159,92),(80,50),(239,130),(7,80)]
        samples += [projected(coords[i]) for i in (7,33,64,129,192,255)]
        if number==0:samples += [projected(p) for p in coords]
        rows=[]
        for x,y in samples:
            expected=nearest(x,y,coords);px,py=projected(coords[expected])
            names.append(f'Galaxy {number+1}, cursor {x},{y}: D selects global nearest system {expected}')
            rows.append((len(names),x,y,expected,px-10,py-8))
        table(f'dk_galaxy_{number}',rows)
        case(f'Galaxy {number+1}: HOME keeps the current system and the following F6 returns to its local chart')
        key(ord('B'));eq(129,'req_planet(a6)');key(133)
        eq('disp_local','disp_type(a6)');eq(129,'middle_planet(a6)')
        wx,wy=coords[129]
        visible=[i for i,(x,y) in enumerate(coords) if abs(x-wx)<=25 and abs(y-wy)<=20]
        rows=[]
        for x,y in ((159,92),(90,45),(228,140),(120,120)):
            gx=wx+trunc((x-159)*40/153);gy=wy+trunc((y-92)*40/153)
            expected=min(visible,key=lambda i:(coords[i][0]-gx)**2+(coords[i][1]-gy)**2)
            px=159+trunc((coords[expected][0]-wx)*153/40)
            py=92+trunc((coords[expected][1]-wy)*153/40)
            names.append(f'Galaxy {number+1}, local cursor {x},{y}: D retains visible-system selection {expected}')
            rows.append((len(names),x,y,expected,px-10,py-8))
        table(f'dk_local_{number}',rows,True)

    case('Galactic D matches single-click selection at exactly the same cursor')
    seed(0);key(132);cursor(80,50);key(ord('D'))
    emit(' move.w req_planet(a6),dk_expected\n move.w #255,req_planet(a6)\n'
         ' clr.w button_pressed(a6)\n'+call('single_click')+
         ' tst.w button_pressed(a6)\n beq fail\n'+call('check_keys')+
         ' move.w dk_expected,d0\n cmp.w req_planet(a6),d0\n bne fail\n')

    case('Galactic D honors the find-by-name no-lock flag once, then resumes cursor selection')
    emit(' move.w #7,req_planet(a6)\n st no_lock(a6)\n');key(ord('D'))
    eq(7,'req_planet(a6)');eq(0,'no_lock(a6)')
    key(ord('D'));eq(nearest(80,50,points(0)),'req_planet(a6)')

    case('D outside either chart only rejects the key and preserves navigation state')
    key(136);eq(0,'disp_type(a6)')
    emit(' move.w #7,req_planet(a6)\n');key(ord('D'))
    eq(7,'req_planet(a6)');eq(0,'disp_type(a6)')
    eq(129,'current(a6)');eq(60,'equip+fuel(a6)')

    case('The same galactic D selection works in witch space without changing its origin')
    emit(' move.w #1,witch_space(a6)\n move.w #33,witch_x(a6)\n move.w #92,witch_y(a6)\n')
    key(132);cursor(80,50);key(ord('D'))
    eq(nearest(80,50,points(0)),'req_planet(a6)');eq(33,'witch_x(a6)');eq(92,'witch_y(a6)')
    emit(call('hide_cursor'))
    tail='''dk_key:
 clr.w button_pressed(a6)
 move.b d0,key_buffer(a6)
 clr.w key_tail(a6)
 move.w #1,key_head(a6)
 move.w #1,key_used(a6)
'''+call('check_keys')+''' rts
dk_cases:
 move.l dk_ptr,a2
 move.w (a2)+,qa_case
 move.w (a2)+,dk_x
 move.w (a2)+,dk_y
 move.w (a2)+,dk_expected
 move.w (a2)+,dk_marker_x
 move.w (a2)+,dk_marker_y
 move.l a2,dk_ptr
'''+call('hide_cursor')+''' move.w dk_x,d0
 sub.w dk_hot_x,d0
 mulu #zoom_x,d0
 move.w d0,cursor_spr+sp_xpos(a6)
 move.w d0,dk_cursor_x
 move.w dk_y,d0
 sub.w dk_hot_y,d0
 mulu #zoom_y,d0
 move.w d0,cursor_spr+sp_ypos(a6)
 move.w d0,dk_cursor_y
'''+call('restore_cursor')+''' moveq #'D',d0
 bsr dk_key
 move.w dk_expected,d0
 cmp.w req_planet(a6),d0
 bne fail
 move.w dk_marker_x,d0
 mulu #zoom_x,d0
 cmp.w hyper_spr+sp_xpos(a6),d0
 bne fail
 move.w dk_marker_y,d0
 mulu #zoom_y,d0
 cmp.w hyper_spr+sp_ypos(a6),d0
 bne fail
 move.w dk_cursor_x,d0
 cmp.w cursor_spr+sp_xpos(a6),d0
 bne fail
 move.w dk_cursor_y,d0
 cmp.w cursor_spr+sp_ypos(a6),d0
 bne fail
 move.w dk_display,d0
 cmp.w disp_type(a6),d0
 bne fail
 cmp.w #129,current(a6)
 bne fail
 cmp.w #60,equip+fuel(a6)
 bne fail
 tst.w key_used(a6)
 bne fail
 subq.w #1,dk_left
 bne dk_cases
 rts
qa_case: dc.w 0
dk_ptr: dc.l 0
dk_left: dc.w 0
dk_x: dc.w 0
dk_y: dc.w 0
dk_expected: dc.w 0
dk_marker_x: dc.w 0
dk_marker_y: dc.w 0
dk_cursor_x: dc.w 0
dk_cursor_y: dc.w 0
dk_hot_x: dc.w 0
dk_hot_y: dc.w 0
dk_display: dc.w 0
'''
    return prefix,''.join(out),tail+''.join(tables),names
