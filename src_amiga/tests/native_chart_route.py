"""Execute the real 68000 route search and K/map input against a Python BFS."""
from collections import deque
from native_special_cargo import galaxy, worlds


def points(number):
    return [(w[1] >> 8, (w[0] >> 8)*127//255) for w in worlds(number)]


def route(number, source, target, fuel):
    xy = points(number)
    parents = {source: source}
    pending = deque([source])
    limit = (fuel//4+1)**2-1
    while pending and target not in parents:
        here = pending.popleft()
        x, y = xy[here]
        for other, (xx, yy) in enumerate(xy):
            if other not in parents and (x-xx)**2+(y-yy)**2 <= limit:
                parents[other] = here
                pending.append(other)
    if target not in parents:
        return []
    path = [target]
    while path[-1] != source:
        path.append(parents[path[-1]])
    return path


def make_suite(root, s):
    prefix = ' include "common.def"\n include "macros.m68"\n'
    for module in ('galaxy', 'bios'):
        src = (root/'asm'/f'{module}.m68').read_text()
        prefix += src[src.index('\tq_vars '+module):src.index('\tq_end_vars '+module)]+'\n'
    out, names, tables = [], [], []
    emit = out.append
    call = lambda n: ' jsr $'+f'{s[n]:x}\n'
    def eq(value, field, size='w'):
        emit(f' cmp.{size} #{value},{field}\n bne fail\n')
    def case(name):
        names.append(name)
        emit(f' move.w #{len(names)},qa_case\n')
    def seed(number):
        a,b,c = galaxy(number)
        emit(f' move.l #{(a<<16)|b},gal_seed(a6)\n move.w #{c},gal_seed+4(a6)\n'
             f' move.w #{number},galaxy_no(a6)\n')
    def key(code):
        emit(f' move.w #{code},d0\n bsr rt_key\n')
    emit(' st game_frozen(a6)\n clr.w display_clock(a6)\n clr.w csr_on(a6)\n'+call('hide_cursor')+call('quiet')+
         ' clr.w witch_space(a6)\n clr.w mission(a6)\n clr.w count_down(a6)\n'
         ' clr.w cockpit_on(a6)\n clr.w controls_locked(a6)\n clr.w jettison_pending(a6)\n'
         ' clr.w check_key(a6)\n move.w #1,equip+fuel(a6)\n')
    for number in range(8):
        seed(number)
        rows = []
        specs = [(129, target, 70) for target in (range(256) if number == 0 else (0,7,33,64,128,129,192,255))]
        specs += [(source,target,fuel) for fuel in (0,3,4,7,8,60,90,120)
                  for source,target in ((0,255),(7,129),(129,7),(255,0),(0,0))]
        for source,target,fuel in specs:
            path = route(number,source,target,fuel)
            names.append(f'Galaxy {number+1}, {source}->{target}, tank {fuel}: exact fewest-hop path ({len(path)} nodes)')
            rows.append([len(names),source,target,fuel,len(path),*path])
        tables.append(f'rt_galaxy_{number}:\n'+''.join(' dc.w '+','.join(map(str,r))+'\n' for r in rows))
        emit(f' lea rt_galaxy_{number},a0\n move.l a0,rt_ptr\n move.w #{len(rows)},rt_left\n bsr rt_rows\n')

    seed(0)
    emit(' move.w #129,current(a6)\n move.w #7,req_planet(a6)\n move.w #70,hull_fuel(a6)\n'
         ' clr.w disp_type(a6)\n'+call('gen_prices'))
    case('Real K dispatch on F5 uses the marked target and full tank, even with only one fuel unit')
    key(132);key(ord('K'))
    eq(2,'route_count(a6)');eq(7,'req_planet(a6)');eq(129,'current(a6)')
    eq(1,'equip+fuel(a6)');eq('disp_galactic','disp_type(a6)')
    case('F6 preserves a route and centres the local chart on the selected target')
    key(133)
    eq(2,'route_count(a6)');eq(7,'middle_planet(a6)');eq('disp_local','disp_type(a6)')
    case('K clears the local route without snapping the target to the mouse')
    emit(' move.w #0,cursor_spr+sp_xpos(a6)\n move.w #16,cursor_spr+sp_ypos(a6)\n')
    key(ord('K'))
    eq(0,'route_count(a6)');eq(7,'req_planet(a6)');eq(7,'middle_planet(a6)')
    case('The next K starts a fresh local search for the marked system')
    key(ord('K'))
    eq(2,'route_count(a6)');eq(7,'req_planet(a6)');eq(7,'middle_planet(a6)')
    case('Selecting the same target preserves the route')
    emit(call('route_selection_changed'))
    eq(2,'route_count(a6)')
    case('HOME changes the selected target but preserves the planned route')
    key(ord('B'));eq(2,'route_count(a6)');eq(129,'req_planet(a6)');eq(7,'route_target(a6)')
    case('A new local target preserves the route and view centre')
    emit(' move.w #7,req_planet(a6)\n'+call('route_find')+call('route_redraw')+
         ' move.w #0,req_planet(a6)\n'+call('route_selection_changed'))
    eq(2,'route_count(a6)');eq(0,'req_planet(a6)');eq(129,'middle_planet(a6)');eq(7,'route_target(a6)')
    case('W delivery destination preserves the old route even when its target is outside the local window')
    x,y = worlds(0)[0][1] >> 8, worlds(0)[0][0] >> 8
    emit(' move.w #7,req_planet(a6)\n'+call('route_find')+
         f' move.b #{x},courier_x(a6)\n move.b #{y},courier_y(a6)\n'
         ' move.w #100,courier_reward(a6)\n')
    key(ord('W'));eq(2,'route_count(a6)');eq(0,'req_planet(a6)');eq(129,'middle_planet(a6)');eq(7,'route_target(a6)')
    emit(' clr.w courier_reward(a6)\n')
    case('D selection on the galactic chart preserves a different planned route endpoint')
    key(132)
    emit(' move.w #7,req_planet(a6)\n'+call('route_find')+
         ' move.w #0,cursor_spr+sp_xpos(a6)\n move.w #16,cursor_spr+sp_ypos(a6)\n')
    key(ord('D'));eq(2,'route_count(a6)');eq(7,'route_target(a6)')
    case('K with an active route clears it silently instead of searching for the newly selected target')
    emit(' move.w #0,req_planet(a6)\n bsr rt_hook_fx\n')
    key(ord('K'));emit(' bsr rt_unhook_fx\n')
    eq(0,'route_count(a6)');eq(0,'rt_beeps');eq(0,'req_planet(a6)');eq(7,'route_target(a6)')
    case('The next K replaces the old destination with the newly marked system')
    key(ord('K'));eq(len(route(0,129,0,70)),'route_count(a6)');eq(0,'route_target(a6)')
    case('K clears an active route even when the newly selected target is unreachable')
    emit(' move.w #7,req_planet(a6)\n clr.w hull_fuel(a6)\n bsr rt_hook_fx\n')
    key(ord('K'));emit(' bsr rt_unhook_fx\n')
    eq(0,'route_count(a6)');eq(0,'rt_beeps');eq(7,'req_planet(a6)')
    case('The next failed K search calls the existing error sound exactly once')
    emit(' bsr rt_hook_fx\n')
    key(ord('K'))
    emit(' bsr rt_unhook_fx\n')
    eq(0,'route_count(a6)');eq(1,'rt_beeps');eq(7,'req_planet(a6)')
    case('Origin equals target is a valid zero-hop route, without an error beep')
    emit(' move.w #129,req_planet(a6)\n bsr rt_hook_fx\n')
    key(ord('K'));emit(' bsr rt_unhook_fx\n')
    eq(1,'route_count(a6)');eq(0,'rt_beeps')
    case('K outside charts is silent and leaves navigation untouched')
    emit(' clr.w disp_type(a6)\n bsr rt_hook_fx\n')
    key(ord('K'));emit(' bsr rt_unhook_fx\n')
    eq(1,'route_count(a6)');eq(0,'rt_beeps');eq(129,'req_planet(a6)')
    for field,value in [('current(a6)',7),('hull_fuel(a6)',90),
                        ('gal_seed(a6)',1234),('gal_seed+4(a6)',1234),('witch_space(a6)',1)]:
        case('Departure-context invalidation: '+field)
        seed(0)
        emit(' clr.w witch_space(a6)\n move.w #129,current(a6)\n move.w #7,req_planet(a6)\n'
             ' move.w #70,hull_fuel(a6)\n'+call('route_find')+
             f' move.w #{value},{field}\n'+call('route_validate'))
        eq(1,'d0');eq(0,'route_count(a6)')
    case('Witch space has no departure planet and K fails safely')
    key(132);emit(' bsr rt_hook_fx\n');key(ord('K'));emit(' bsr rt_unhook_fx\n')
    eq(0,'route_count(a6)');eq(1,'rt_beeps')
    case('New system/commander generation clears a route even if coordinates match')
    seed(0)
    emit(' clr.w witch_space(a6)\n'+call('route_find')+call('gen_prices'))
    eq(0,'route_count(a6)')
    tail = '''
rt_rows:
 move.l rt_ptr,a0
 move.w (a0)+,qa_case
 move.w (a0)+,current(a6)
 move.w (a0)+,req_planet(a6)
 move.w (a0)+,hull_fuel(a6)
 move.w (a0)+,rt_count
 move.l a0,rt_ptr
 move.l #305419896,rseed1(a6)
 move.w #1234,rseed3(a6)
 move.w #55,this_planet(a6)
'''+call('route_find')+'''
 move.w rt_count,d1
 cmp.w route_count(a6),d1
 bne fail
 tst.w d1
 beq.s rt_absent
 cmp.w #1,d0
 bne fail
 lea route_queue(a6),a1
 move.l rt_ptr,a0
 subq.w #1,d1
rt_node:
 move.w (a0)+,d2
 cmp.w (a1)+,d2
 bne fail
 dbra d1,rt_node
 move.l a0,rt_ptr
 bra.s rt_preserved
rt_absent:
 tst.w d0
 bne fail
rt_preserved:
 cmp.l #305419896,rseed1(a6)
 bne fail
 cmp.w #1234,rseed3(a6)
 bne fail
 cmp.w #55,this_planet(a6)
 bne fail
 cmp.w #1,equip+fuel(a6)
 bne fail
 subq.w #1,rt_left
 bne rt_rows
 rts
rt_key:
 clr.w button_pressed(a6)
 move.b d0,key_buffer(a6)
 clr.w key_tail(a6)
 move.w #1,key_head(a6)
 move.w #1,key_used(a6)
'''+call('check_keys')+''' rts
rt_hook_fx:
 clr.w rt_beeps
 lea $'''+f'{s["fx"]:x}'+''',a0
 move.l (a0),rt_fx
 move.w 4(a0),rt_fx+4
 move.w #20217,(a0)
 lea rt_fx_stub,a1
 move.l a1,2(a0)
 rts
rt_unhook_fx:
 lea $'''+f'{s["fx"]:x}'+''',a0
 move.l rt_fx,(a0)
 move.w rt_fx+4,4(a0)
 rts
rt_fx_stub:
 cmp.w #sfx_error,d0
 bne.s rt_fx_done
 addq.w #1,rt_beeps
rt_fx_done:
 rts
qa_case: dc.w 0
rt_ptr: dc.l 0
rt_left: dc.w 0
rt_count: dc.w 0
rt_beeps: dc.w 0
rt_fx: ds.b 6
'''
    return prefix, ''.join(out), tail+''.join(tables), names
