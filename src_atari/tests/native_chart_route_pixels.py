"""Native route overlays, local clipping, protected map ink and repaint captures."""
LINES = [(160,92,x,y) for x,y in ((160,92),(319,92),(0,92),(160,16),(160,169),
         (319,169),(319,16),(0,169),(0,16),(200,110),(180,150),(120,150),(50,100),
         (50,60),(140,20),(200,20),(300,80),(-90,20),(450,210),(160,-200),(160,500))]
LINES += [(-100,90,450,90),(160,-100,160,500),(-200,-100,500,250),
          (-200,250,500,-100),(-100,-100,-10,400),(330,-100,450,300),
          (-100,0,450,15),(-100,170,450,200),(0,16,319,169),(319,16,0,169)]
MARKERS = [(160,92),(160,90),(159,92),(0,16),(319,169),(200,110),(50,60),(100,10),(100,180)]
VIEWS = [('galactic',129),('local',129),('local',7),('local',0),('local',242)]


def make_suite(root,s):
    source=(root/'asm/galaxy.m68').read_text()
    prefix=' include "common.def"\n include "macros.m68"\n'+source[source.index('\tq_vars galaxy'):source.index('\tq_end_vars galaxy')]+'\n'
    if root.name=='src_atari':prefix+='scr_bytes: equ 32000\n'
    out,names=[],[]
    emit=out.append
    call=lambda n:' jsr $'+f'{s[n]:x}\n'
    def case(name):
        names.append(name);emit(f' move.w #{len(names)},qa_case\n')
    def shot(label):emit(f' move.l scr_base(a6),qa_frame\nsnap_{label}:\n nop\n')
    emit(' st game_frozen(a6)\n clr.w display_clock(a6)\n clr.w csr_on(a6)\n'+call('hide_cursor')+call('quiet')+
         ' clr.w witch_space(a6)\n clr.w mission(a6)\n clr.w count_down(a6)\n'
         ' move.l #1514799688,gal_seed(a6)\n move.w #46931,gal_seed+4(a6)\n clr.w galaxy_no(a6)\n'
         ' move.w #129,current(a6)\n move.w #0,req_planet(a6)\n move.w #70,hull_fuel(a6)\n'
         ' move.w #60,equip+fuel(a6)\n'+call('gen_prices'))
    for i,line in enumerate(LINES):
        case('Protected clipped yellow route segment '+str(line))
        emit(' bsr rp_clear\n clr.l cent_x(a6)\n moveq #lgt_green,d0\n'+call('set_colour'))
        for x,y in MARKERS:
            emit(f' move.w #{x},d0\n move.w #{y},d1\n'+call('ui_plot' if root.name=='src_amiga' else 'plotxy'))
        emit(' moveq #yellow,d0\n'+call('set_colour'))
        for reg,value in enumerate(line):emit(f' move.w #{value},d{reg}\n')
        emit(call('route_line'))
        shot(f'line_{i:02d}')
    for i,(mode,centre) in enumerate(VIEWS):
        case(f'Full {mode} chart, centre {centre}: overlay and complete removal')
        emit(' clr.w route_count(a6)\n move.w #0,req_planet(a6)\n')
        if mode=='galactic':emit(call('galactic_chart'))
        else:
            emit(f' move.w #{centre},middle_planet(a6)\n move.w #1,route_refresh(a6)\n'+
                 call('local_chart_repaint')+' clr.w route_refresh(a6)\n')
        emit(call('hide_cursor'));shot(f'view_{i}_base')
        emit(call('route_find')+f' moveq #{int(mode=="local")},d7\n'+call('route_draw'))
        shot(f'view_{i}_overlay')
        emit(call('restore_cursor')+call('route_redraw')+call('hide_cursor'))
        shot(f'view_{i}_redraw')
        emit(call('restore_cursor')+call('route_chart_key')+call('hide_cursor'))
        shot(f'view_{i}_cleared')
        emit(call('restore_cursor')+call('route_chart_key')+call('hide_cursor'))
        shot(f'view_{i}_researched')
        # Build a reference with the new selection, retaining the cached old path.
        emit(' move.w #7,req_planet(a6)\n'+call('route_selection_changed')+
             ' move.w route_count(a6),rp_count\n clr.w route_count(a6)\n'+
             call('restore_cursor')+call('route_redraw')+call('hide_cursor')+
             ' move.w rp_count,route_count(a6)\n')
        shot(f'view_{i}_selected_base')
        emit(f' moveq #{int(mode=="local")},d7\n'+call('route_draw'))
        shot(f'view_{i}_selected_overlay')
        emit(' cmp.w #6,route_count(a6)\n bne fail\n cmp.w #0,route_target(a6)\n bne fail\n')
        emit(call('restore_cursor'))
    tail='''rp_clear:
'''+(call('wait_clear') if 'wait_clear' in s else '')+''' move.l scr_base(a6),a0
 move.w #scr_bytes/4-1,d7
.loop:
 clr.l (a0)+
 dbra d7,.loop
 rts
qa_case: dc.w 0
qa_frame: dc.l 0
rp_count: dc.w 0
'''
    return prefix,''.join(out),tail,names
