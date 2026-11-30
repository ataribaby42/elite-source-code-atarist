"""Native visibility, pickup boundaries and unchanged missile proximity fuses."""
from native_id_indicator import make_suite as helpers


def make_suite(root, s):
    prefix, _, tail, _ = helpers(root, s)
    out, names = [], []
    emit = out.append
    call = lambda name: f' jsr ${s[name]:x}\n'
    def eq(value, field, size='w'):
        emit(f' cmp.{size} #{value},{field}\n bne fail\n')
    def case(name):
        names.append(name)
        emit(f' move.w #{len(names)},qa_case\n bsr qa_world\n')
        emit(' clr.w id_trigger(a6)\n clr.w no_entry(a6)\n')
    def create(model, slot=3, z=0):
        emit(f' lea objects+{slot}*obj_len(a6),a4\n move.b #1,flags(a4)\n move.w #{model},type(a4)\n'+call('create_object'))
        emit(f' move.l a4,a5\n move.w #{slot},this_obj(a6)\n move.w #unit,x_vector+i(a5)\n move.w #unit,y_vector+j(a5)\n move.w #unit,z_vector+k(a5)\n move.l #{z},zpos(a5)\n')

    emit(' bsr qa_world\n clr.w csr_on(a6)\n clr.w display_clock(a6)\n'+call('ship_apply'))
    emit(' move.w hull_fuel(a6),equip+fuel(a6)\n'+call('prepare_cockpit')+call('front_view'))
    # Check both sides of every radius-driven LOD boundary with the real
    # projection and drawing queue, including one-pixel and cross pixels.
    for model, radius, hit_radius in (('missile',20,11),('barrel',25,14)):
        distances=sorted({radius*512//r+d for r in (1,2,3,4) for d in (0,1)})
        for distance in distances:
            projected=radius*512//distance
            for buffer in (1,2):
                case(f'{model} at {distance}, buffer {buffer}: projected radius {projected}, correct visibility')
                create(model,z=distance)
                eq(radius,'obj_rad(a5)');eq(hit_radius,'hits_rad(a5)')
                emit(f' move.l screen{buffer}_ptr(a6),scr_base(a6)\n'+call('clear_image'))
                if 'wait_clear' in s: emit(call('wait_clear'))
                emit(' lea objects+3*obj_len(a6),a5\n'+call('get_range')+call('draw_object'))
                eq(projected,'scr_radius(a5)')
                emit(' tst.l next_record(a6)\n'+(' beq fail\n' if projected else ' bne fail\n'))
                emit(call('draw_all'))
                if projected <= 2:
                    emit(' bsr qa_size_count_pixels\n')
                    eq((0,1,5)[projected],'d6')

    # Use COLLISION, not SALVAGE directly: the latter deliberately assumes
    # its caller already checked distance. Exercise every player hull.
    for hull in range(13):
        for distance in (74,75,76,125,150):
            case(f'Player hull {hull}: cargo scoop at range {distance}, boundary 75')
            emit(f' move.w #{hull},player_ship(a6)\n'+call('ship_apply'))
            create('barrel')
            emit(f' move.l #-{distance},ypos(a5)\n clr.l zpos(a5)\n move.w #1,equip+fuel_scoop(a6)\n move.w #1,cargo_type(a5)\n move.l #123456,cargo_mass(a5)\n')
            emit(' lea hold(a6),a0\n moveq #max_products-1,d7\nqa_hold_'+str(len(names))+':\n clr.l (a0)+\n dbra d7,qa_hold_'+str(len(names))+'\n')
            emit(call('get_range')+call('collision'))
            eq(123456 if distance<=75 else 0,'hold+4(a6)','l')
            eq(0,'game_over(a6)')
            emit(' btst #remove,flags(a5)\n'+(' beq fail\n' if distance<=75 else ' bne fail\n'))

    for model in ('adder','krait','boa'):
        for delta in (-1,0,1):
            for behind in (False,True):
                case(f'{model}: NPC scoop boundary offset {delta}, behind={behind}')
                create(model,z=10000)
                emit(' moveq #0,d0\n move.w obj_rad(a5),d0\n')
                emit(f' add.w #{41+delta},d0\n'+(' neg.l d0\n' if behind else '')+' add.l #10000,d0\n move.l d0,qa_size_cargo_z\n')
                create('barrel',5)
                emit(' move.l qa_size_cargo_z,zpos(a5)\n move.w #1,cargo_type(a5)\n move.l a5,a4\n lea objects+3*obj_len(a6),a5\n move.l a4,loot_target(a5)\n move.l radio_instance(a4),loot_serial(a5)\n move.l a5,loot_owner(a4)\n move.l radio_instance(a5),loot_owner_serial(a4)\n move.w #loot_encounter,loot_mode(a5)\n move.w #log_loot,logic(a5)\n')
                emit(call('get_range')+call('do_loot'))
                eq(int(delta<=0 and not behind),'loot_count(a5)')
                emit(' btst #remove,objects+5*obj_len+flags(a6)\n'+(' beq fail\n' if delta<=0 and not behind else ' bne fail\n'))

    for distance in (299,300,301):
        case(f'Incoming missile retains its exclusive 300-unit proximity boundary: {distance}')
        create('missile',4,distance)
        emit(' move.w #log_missile,logic(a5)\n'+call('get_range')+call('do_missile'))
        eq(60 if distance<300 else 96,'energy(a6)')
        eq('log_exploding' if distance<300 else 'log_missile','logic(a5)')
    for role in ('log_locked','log_ai_missile'):
        for distance in (188,189,190):
            case(f'{role}: Cobra target keeps its original proximity boundary at {distance}')
            create('cobra',3,1000)
            eq(94,'obj_rad(a5)')
            emit(' clr.w ecm_fitted(a5)\n move.w #act_nothing,attack_type(a5)\n')
            create('missile',4,1000-distance)
            emit(f' lea objects+3*obj_len(a6),a4\n move.l a4,target(a5)\n move.w #{role},logic(a5)\n'+call('get_range')+call('do_locked'))
            eq('log_exploding' if distance<190 else role,'logic(a5)')

    g=s.get('_geometry',{})
    zx=g.get('zoom_x',1);zy=g.get('zoom_y',1)
    cx=g.get('x_left',32)+(g.get('x_max',127)-g.get('x_min',-128)+1)//2
    cy=g.get('y_top',8)+(g.get('y_max',55)-g.get('y_min',-56)+1)//2
    points=[(cx+x*zx+dx,cy+y*zy+dy) for y in range(-4,5) for x in range(-4,5) for dy in range(zy) for dx in range(zx)]
    tail+='qa_size_cargo_z: dc.l 0\nqa_size_points:\n'+''.join(f' dc.w {x},{y}\n' for x,y in points)
    tail+='qa_size_count_pixels:\n moveq #0,d6\n lea qa_size_points,a2\n move.w #'+str(len(points)-1)+',d7\n.loop:\n move.w (a2)+,d0\n move.w (a2)+,d1\n bsr qa_pixel\n tst.w d0\n beq.s .next\n addq.w #1,d6\n.next:\n dbra d7,.loop\n rts\n'
    return prefix,''.join(out),tail,names
