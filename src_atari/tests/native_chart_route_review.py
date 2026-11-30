"""Route review: real hull tanks, full BFS queues, UI lifecycle and manual capture."""
from collections import deque
from native_chart_route import points, route
from native_special_cargo import galaxy


def make_suite(root,s):
    prefix=' include "common.def"\n include "macros.m68"\n'
    for module in ('galaxy','bios','flight'):
        src=(root/'asm'/f'{module}.m68').read_text()
        prefix+=src[src.index('\tq_vars '+module):src.index('\tq_end_vars '+module)]+'\n'
    if root.name=='src_atari':prefix+='zoom_x: equ 1\nzoom_y: equ 1\n'
    out,names,tables=[],[],[]
    emit=out.append
    call=lambda name:' jsr '+str(s[name])+'\n'
    def case(name):
        names.append(name);emit(f' move.w #{len(names)},qa_case\n')
    def eq(value,field,size='w'):emit(f' cmp.{size} #{value},{field}\n bne fail\n')
    def seed(number):
        a,b,c=galaxy(number)
        emit(f' move.l #{a*65536+b},gal_seed(a6)\n move.w #{c},gal_seed+4(a6)\n'
             f' move.w #{number},galaxy_no(a6)\n move.w #129,current(a6)\n')
    def key(value):emit(f' move.w #{value},d0\n bsr rr_key\n')
    def expect(number,source,target,fuel):
        path=route(number,source,target,fuel)
        eq(len(path),'route_count(a6)')
        if path:
            name=f'rr_path_{len(tables)}'
            tables.append(name+': dc.w '+','.join(map(str,path))+'\n')
            emit(f' lea {name},a0\n lea route_queue(a6),a1\n move.w #{len(path)-1},d7\n'
                 ' bsr rr_compare\n bsr rr_hops\n')
    emit(' clr.w csr_on(a6)\n clr.w display_clock(a6)\n'+call('hide_cursor')+call('quiet')+
         ' clr.w witch_space(a6)\n clr.w mission(a6)\n clr.w count_down(a6)\n'
         ' clr.w controls_locked(a6)\n clr.w jettison_pending(a6)\n clr.w check_key(a6)\n'
         ' clr.w cockpit_on(a6)\n move.w #1,equip+fuel(a6)\n')
    seed(0)
    for hull,fuel in enumerate((70,60,70,80,60,85,80,90,100,125,50,60,60)):
        case(f'Hull {hull}: actual SHIP_APPLY tank {fuel}, exact path and every hop accepted by FUEL_DISTANCE')
        emit(f' move.w #{hull},player_ship(a6)\n'+call('ship_apply')+
             ' move.w #33,req_planet(a6)\n'+call('route_find'))
        eq(fuel,'hull_fuel(a6)');eq(fuel,'route_fuel(a6)');eq(1,'equip+fuel(a6)')
        expect(0,129,33,fuel)
    for number in range(8):
        xy=points(number);seen={129:129};pending=deque([129])
        while pending:
            here=pending.popleft();x,y=xy[here]
            for other,(xx,yy) in enumerate(xy):
                if other not in seen and (x-xx)**2+(y-yy)**2<=323:
                    seen[other]=here;pending.append(other)
        target=list(seen)[-1]
        case(f'Galaxy {number+1}: discover all {len(seen)} connected systems without overflowing the 256-node queue')
        seed(number)
        emit(f' move.w #{target},req_planet(a6)\n move.w #70,hull_fuel(a6)\n'+call('route_find'))
        expect(number,129,target,70)
        emit(' lea route_parent(a6),a0\n move.w #255,d7\n moveq #0,d0\n bsr rr_visited\n')
        eq(len(seen),'d0')
    for field,value in (('current(a6)',256),('current(a6)',65535),('req_planet(a6)',256),('req_planet(a6)',65535)):
        case('Reject out-of-range system index '+field+' = '+str(value))
        seed(0)
        emit(f' move.w #7,req_planet(a6)\n move.w #1,route_count(a6)\n move.w #{value},{field}\n'+call('route_find'))
        eq(0,'d0');eq(0,'route_count(a6)')

    seed(0)
    emit(' clr.w player_ship(a6)\n'+call('ship_apply')+call('gen_prices')+
         ' move.w #33,req_planet(a6)\n')
    case('X no longer starts or clears a route; K dispatch remains chart-only')
    key(132);key(ord('X'));eq(0,'route_count(a6)')
    key(ord('K'));expect(0,129,33,70)
    key(ord('X'));eq(len(route(0,129,33,70)),'route_count(a6)')
    case('A real mouse click selects Lave while retaining the original planned destination')
    x,y=points(0)[7];sx=x*319//255;sy=16+y*153//127
    emit(call('hide_cursor')+f' move.w #({sx}-10)*zoom_x,cursor_spr+sp_xpos(a6)\n'
         f' move.w #({sy}-8)*zoom_y,cursor_spr+sp_ypos(a6)\n'+call('restore_cursor')+
         ' clr.w button_pressed(a6)\n'+call('single_click')+call('check_keys'))
    eq(7,'req_planet(a6)');eq(33,'route_target(a6)');eq(len(route(0,129,33,70)),'route_count(a6)')
    case('Repeated F6 recentres on the selected planet without changing the stored route')
    key(133)
    emit(call('hide_cursor')+' move.w #152*zoom_x,cursor_spr+sp_xpos(a6)\n'
         ' move.w #85*zoom_y,cursor_spr+sp_ypos(a6)\n'+call('restore_cursor'))
    key(133)
    eq(7,'middle_planet(a6)');eq(33,'route_target(a6)');eq(len(route(0,129,33,70)),'route_count(a6)')
    for page in (134,136,137,ord('=')):
        case(f'UI page key {page}: K is inert; returning to F5 preserves the active route')
        key(page);eq(0,'disp_type(a6)');key(ord('K'))
        eq(len(route(0,129,33,70)),'route_count(a6)')
        key(132);eq(33,'route_target(a6)')
    case('Planning and clearing during a jump countdown do not change the destination or reserved fuel')
    emit(' move.w #5,count_down(a6)\n move.w #30000,count_jiffy(a6)\n'
         ' move.w #56,fuel_needed(a6)\n clr.w jump_type(a6)\n move.w #7,req_planet(a6)\n')
    key(ord('K'));eq(0,'route_count(a6)')
    key(ord('K'));eq(2,'route_count(a6)')
    eq(7,'req_planet(a6)');eq(129,'current(a6)');eq(56,'fuel_needed(a6)');eq(0,'jump_type(a6)')
    emit(' clr.w count_down(a6)\n')
    case('Actual save/restore discards the transient route while restoring the commander and hull')
    emit(call('save_state')+' move.w #7,current(a6)\n'+call('restore_state'))
    eq(0,'route_count(a6)');eq(129,'current(a6)');eq(129,'req_planet(a6)');eq(70,'hull_fuel(a6)')
    case('The selected-route manual image comes from the real K command and game palette')
    emit(' move.w #60,equip+fuel(a6)\n move.w #33,req_planet(a6)\n')
    key(132);key(ord('K'))
    expect(0,129,33,70)
    emit(' st no_lock(a6)\n moveq #0,d0\n'+call('s_planet')+call('hide_cursor'))
    if root.name=='src_amiga':
        emit(' lea '+str(s['palette'])+',a0\n lea qa_palette,a1\n moveq #15,d7\n'
             'rr_palette_copy:\n move.w (a0)+,(a1)+\n dbra d7,rr_palette_copy\n')
    emit(' move.l scr_base(a6),qa_frame\nsnap_manual_route:\n nop\n')
    tail='''rr_key:
 clr.w button_pressed(a6)
 move.b d0,key_buffer(a6)
 clr.w key_tail(a6)
 move.w #1,key_head(a6)
 move.w #1,key_used(a6)
'''+call('check_keys')+''' rts
rr_compare:
 move.w (a0)+,d0
 cmp.w (a1)+,d0
 bne fail
 dbra d7,rr_compare
 rts
rr_visited:
 tst.w (a0)+
 bmi.s .next
 addq.w #1,d0
.next:
 dbra d7,rr_visited
 rts
rr_hops:
 move.w current(a6),-(sp)
 move.w req_planet(a6),-(sp)
 lea route_queue(a6),a0
 move.l a0,rr_ptr
 move.w route_count(a6),d0
 subq.w #1,d0
 move.w d0,rr_left
 beq.s .done
.hop:
 move.l rr_ptr,a0
 move.w (a0)+,current(a6)
 move.w (a0),req_planet(a6)
 move.l a0,rr_ptr
'''+call('fuel_distance')+''' cmp.w route_fuel(a6),d0
 bhi fail
 subq.w #1,rr_left
 bne.s .hop
.done:
 move.w (sp)+,req_planet(a6)
 move.w (sp)+,current(a6)
 rts
qa_case: dc.w 0
qa_frame: dc.l 0
qa_palette: ds.w 16
rr_ptr: dc.l 0
rr_left: dc.w 0
'''
    return prefix,''.join(out),tail+''.join(tables),names
