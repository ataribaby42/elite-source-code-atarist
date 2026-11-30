"""Real cargo ejection, single-roll distraction and combat/faction regressions."""
from native_pirate_loot import make_suite as helpers


def make_suite(root, s):
    prefix, _, tail, _ = helpers(root, s)
    out, names = [], []
    emit = out.append
    call = lambda n: f' jsr ${s[n]:x}\n'
    def eq(v, field, size='w'):
        emit(f' cmp.{size} #{v},{field}\n bne fail\n')
    def case(name):
        names.append(name)
        emit(f' move.w #{len(names)},qa_case\n bsr bait_world\n')
    def obj(slot=3, model='krait', z=1000):
        emit(f' lea objects+{slot}*obj_len(a6),a4\n move.w #{model},d0\n moveq #0,d4\n moveq #0,d5\n move.l #{z},d6\n bsr qa_create\n')
    def attacker(slot=3, model='krait', z=1000):
        obj(slot,model,z)
        emit(' move.w #log_attack,logic(a4)\n clr.l target(a4)\n bset #angry,flags(a4)\n move.w vel_max(a4),velocity(a4)\n')
    def eject(commodity=1):
        emit(f' moveq #{commodity},d0\n'+call('jettison_cargo'))
    def offered():
        attacker(); eject(); eq(1,'d0'); emit(' bsr bait_find\n')
        eq('loot_jettisoned','objects+3*obj_len+loot_mode(a6)')
    def hunter(slot=3):
        emit(f' lea objects+{slot}*obj_len(a6),a5\n move.w #{slot},this_obj(a6)\n move.w #{slot},retarget_slot(a6)\n')
    def hostile(slot=3):
        eq(0,f'objects+{slot}*obj_len+loot_mode(a6)')
        eq('log_attack',f'objects+{slot}*obj_len+logic(a6)')
        eq(0,f'objects+{slot}*obj_len+target(a6)','l')
    r=s['rand']
    emit(f' move.l ${r:x},qa_saved_rand\n move.w ${r+4:x},qa_saved_rand+4\n move.w #$4ef9,${r:x}\n move.l #bait_rand,${r+2:x}\n')

    case('All 100 outcomes: exactly 50 accept, one roll per ejection and no retarget rerolls')
    emit(' clr.w bait_probability\n clr.w bait_accepted\nbait_probability_loop:\n bsr bait_world\n move.w bait_probability,qa_roll\n')
    attacker();eject();eq(1,'d0');eq(1,'qa_roll_calls')
    emit(' bsr bait_find\n cmp.w #50,bait_probability\n bhs.s bait_declined\n addq.w #1,bait_accepted\n')
    eq('loot_jettisoned','objects+3*obj_len+loot_mode(a6)')
    emit(' lea objects+3*obj_len(a6),a0\n cmpa.l loot_owner(a4),a0\n bne fail\n cmpa.l loot_target(a0),a4\n bne fail\n bra.s bait_probability_next\nbait_declined:\n')
    hostile();eq(0,'loot_owner(a4)','l')
    emit('bait_probability_next:\n')
    hunter();emit(call('retarget')+call('retarget'));eq(1,'qa_roll_calls')
    emit(' addq.w #1,bait_probability\n cmp.w #100,bait_probability\n blo bait_probability_loop\n')
    eq(50,'bait_accepted')

    for model in ('krait','gecko','moray','adder','mamba','asp','sidewinder','boa','wolf'):
        case(model+': stops firing, retains faction/max speed and reserves the real payload')
        attacker(model=model)
        emit(' move.w vel_max(a4),bait_max\n move.w #1,ai_laser(a4)\n move.w #8,ai_laser_burst(a4)\n move.l #1234,ai_laser_target(a4)\n')
        eject();eq(1,'d0');emit(' bsr bait_find\n')
        eq(1,'cargo_type(a4)');eq(1000000,'cargo_mass(a4)','l');eq(1000000,'hold+4(a6)','l')
        hunter();eq('typ_pirate','ship_type(a5)');eq('log_loot','logic(a5)');eq('no_target','target(a5)','l')
        eq(0,'ai_laser(a5)');eq(0,'ai_laser_burst(a5)');eq(0,'ai_laser_target(a5)','l')
        emit(' move.w bait_max,d0\n cmp.w vel_max(a5),d0\n bne fail\n moveq #0,d0\n move.w velocity(a5),d0\n mulu #5,d0\n cmp.w bait_max,d0\n bhi fail\n')

    for model in ('ferdelance','viper','cobra','python','shuttle','transporter','thargoid','constr','cougar','worm'):
        case(model+': never distracted, even while its target is the player')
        attacker(model=model);eject();eq(1,'d0');eq(0,'qa_roll_calls');hostile()
        if model=='ferdelance':eq('typ_bounty','objects+3*obj_len+ship_type(a6)')
    for name,change in (
        ('removed',' bset #remove,flags(a4)\n'),
        ('not in use',' bclr #in_use,flags(a4)\n'),
        ('other target',' lea objects+8*obj_len(a6),a0\n move.l a0,target(a4)\n'),
        ('no target',' move.l #no_target,target(a4)\n'),
        ('no attack ability',' move.w #act_nothing,attack_type(a4)\n'),
        ('cruising',' move.w #log_cruise,logic(a4)\n'),
        ('exploding',' move.w #log_exploding,logic(a4)\n'),
        ('launching',' move.w #log_takeoff,logic(a4)\n'),
        ('station departure',' move.w #log_peel_off,logic(a4)\n move.w #log_departure_wait,next_logic(a4)\n'),
        ('already collecting',' move.w #loot_encounter,loot_mode(a4)\n'),
        ('already at capacity',' move.w #loot_capacity,loot_count(a4)\n'),
        ('one unit beyond range',' move.l #3697,zpos(a4)\n'),
    ):
        case('No probability roll for '+name)
        attacker();emit(change);eject();eq(1,'d0');eq(0,'qa_roll_calls')
    for logic in ('log_attack','log_peel_off','log_run_off','log_avoid'):
        case(logic+': actual combat phase is eligible at the range boundary')
        attacker(z=3696);emit(f' move.w #{logic},logic(a4)\n');eject();eq(1,'qa_roll_calls')
        eq('loot_jettisoned','objects+3*obj_len+loot_mode(a6)')

    for roll in (0,99):
        case(f'Two pirates, one container: first roll {roll}, second gets only an unclaimed offer')
        attacker(3);attacker(4);emit(f' move.w #{roll},qa_roll\n st bait_second_accept\n');eject();eq(1,'d0')
        eq(1 if not roll else 2,'qa_roll_calls');emit(' bsr bait_find\n')
        owner=3 if not roll else 4;other=4 if not roll else 3
        emit(f' lea objects+{owner}*obj_len(a6),a0\n cmpa.l loot_owner(a4),a0\n bne fail\n')
        hostile(other)
    case('Two accepted drops reserve two different containers without replacing the first objective')
    attacker(3);attacker(4);eject();eq(1,'d0');emit(' move.l objects+3*obj_len+loot_target(a6),bait_first\n')
    eject();eq(1,'d0');eq(2,'qa_roll_calls')
    emit(' move.l bait_first,d0\n cmp.l objects+3*obj_len+loot_target(a6),d0\n bne fail\n cmp.l objects+4*obj_len+loot_target(a6),d0\n beq fail\n tst.l objects+4*obj_len+loot_target(a6)\n beq fail\n')

    for event in ('pickup','removed','destroyed','recycled','timeout'):
        case(event+': returns to normal combat and cannot gather unrelated cargo')
        offered();hunter();emit(' move.w #17,pirate_truce(a5)\n')
        if event=='pickup':emit(' move.l #1050,zpos(a4)\n')
        elif event=='removed':emit(' bset #remove,flags(a4)\n'+call('remove_objects'))
        elif event=='destroyed':emit(' st npc_kill(a6)\n'+call('explode_object')+' clr.w npc_kill(a6)\n')
        elif event=='recycled':emit(call('create_object'))
        else:emit(' move.w #loot_approach_steps-1,loot_steps(a5)\n')
        hunter();emit(call('do_loot'))
        if event=='pickup':eq(1,'loot_count(a5)')
        eq(0,'loot_mode(a5)');eq('log_cruise','logic(a5)');eq(0,'loot_target(a5)','l')
        emit(' btst #angry,flags(a5)\n beq fail\n'+call('retarget'));hostile();eq(1,'qa_roll_calls')
    case('A retarget turn immediately after cargo removal also resumes combat without rerolling')
    offered();hunter();emit(' bset #remove,flags(a4)\n'+call('remove_objects'));hunter();emit(call('retarget'));hostile();eq(1,'qa_roll_calls')

    case('Viper still selects a distracted pirate and an actual police laser hit interrupts collection')
    offered();obj(8,'viper',1200)
    hunter(8);emit(call('retarget'));eq('log_attack','logic(a5)')
    emit(' lea objects+3*obj_len(a6),a0\n cmpa.l target(a5),a0\n bne fail\n moveq #1,d0\n'+call('damage_target'))
    eq(0,'objects+3*obj_len+loot_mode(a6)')
    emit(' cmpa.l objects+3*obj_len+target(a6),a5\n bne fail\n bsr bait_find\n');eq(0,'loot_owner(a4)','l')
    case('An actual player laser hit ends distraction and revokes Scramble ID neutrality')
    offered();hunter();emit(' move.w #17,pirate_truce(a5)\n st in_sights(a6)\n move.w #1,hit_check(a6)\n move.w #1,laser_power(a6)\n clr.w obj_hit(a6)\n clr.l this_xpos(a5)\n clr.l this_ypos(a5)\n move.l #1000,this_zpos(a5)\n'+call('check_hit'))
    eq(0,'loot_mode(a5)');eq(0,'pirate_truce(a5)');eq(0,'target(a5)','l')
    emit(' bsr bait_find\n');eq(0,'loot_owner(a4)','l')
    case('A missile actually launched at the collector interrupts it and releases the container')
    offered();hunter();emit(' move.l a5,target_ptr(a6)\n move.w #2,missile_state(a6)\n move.w #2,equip+missiles(a6)\n'+call('fire_missile'))
    hostile();eq(1,'obj_ctr+missile(a6)','b');emit(' bsr bait_find\n');eq(0,'loot_owner(a4)','l')
    case('A pirate missile already travelling towards the player is not recalled or retargeted')
    attacker();obj(8,'missile',2000);emit(' move.w #log_missile,logic(a4)\n clr.l target(a4)\n')
    eject();eq('loot_jettisoned','objects+3*obj_len+loot_mode(a6)')
    eq('log_missile','objects+8*obj_len+logic(a6)');eq(0,'objects+8*obj_len+target(a6)','l')
    emit(' btst #remove,objects+8*obj_len+flags(a6)\n bne fail\n')

    for amount in (1,999,500000,1000000,1500000):
        case(f'Real ejection preserves the exact {amount}-gram transaction and speed 1..2')
        attacker();emit(f' move.l #{amount},hold+4(a6)\n');eject();eq(1,'d0');emit(' bsr bait_find\n')
        eq(min(amount,1000000),'cargo_mass(a4)','l');eq(max(0,amount-1000000),'hold+4(a6)','l')
        emit(' move.w velocity(a4),d0\n cmp.w #1,d0\n blo fail\n cmp.w #2,d0\n bhi fail\n cmp.w vel_max(a4),d0\n bne fail\n tst.w z_vector+4(a4)\n bpl fail\n')
    for name,change,commodity in (
        ('empty hold',' clr.l hold+4(a6)\n',1),
        ('docked',' st docked(a6)\n',1),
        ('ineligible commodity','',17),
        ('full bubble',' lea objects(a6),a0\n moveq #max_objects-1,d7\nbait_fill:\n bset #in_use,flags(a0)\n lea obj_len(a0),a0\n dbra d7,bait_fill\n',1),
    ):
        case('Failed '+name+' ejection never offers cargo or changes combat')
        attacker();emit(change);eject(commodity);eq(-1 if name=='full bubble' else 0,'d0');eq(0,'qa_roll_calls');hostile()
        eq(0 if name=='empty hold' else 2000000,'hold+4(a6)','l')

    # Actual steering and movement, including the slowest collector and the
    # new rearward drift; capture the one real cargo pointer after ejection.
    for model in ('adder','krait'):
        case(model+': catches the rearward moving offer, collects once, then resumes fighting')
        attacker(model=model,z=-1400);eject();eq(1,'d0');emit(' bsr bait_find\n move.l a4,bait_cargo\n clr.w bait_frames\n')
        loop='bait_chase_'+model
        emit(loop+':\n');hunter();emit(call('get_range')+call('do_logic')+call('orthogonal')+call('move'))
        emit(' move.l bait_cargo,a4\n btst #remove,flags(a4)\n bne.s '+loop+'_done\n move.l a4,a5\n'+call('get_range')+call('do_logic')+call('orthogonal')+call('move')+' addq.w #1,bait_frames\n cmp.w #loot_approach_steps,bait_frames\n bhs fail\n bra '+loop+'\n'+loop+'_done:\n')
        hunter();eq(1,'loot_count(a5)');eq(0,'loot_mode(a5)');emit(call('retarget'));hostile()

    emit(f' move.l qa_saved_rand,${r:x}\n move.w qa_saved_rand+4,${r+4:x}\n')
    tail+='''bait_world:
 bsr qa_world
 clr.w docked(a6)
 clr.w witch_space(a6)
 clr.w qa_roll
 clr.w qa_roll_calls
 clr.w bait_second_accept
 move.l #$10000000,planet_range(a6)
 lea hold(a6),a0
 moveq #max_products-1,d7
.hold:
 clr.l (a0)+
 dbra d7,.hold
 move.l #2000000,hold+4(a6)
 rts
bait_find:
 lea objects(a6),a4
 moveq #max_objects-1,d7
.scan:
 btst #in_use,flags(a4)
 beq.s .next
 cmp.w #barrel,type(a4)
 beq.s .found
.next:
 lea obj_len(a4),a4
 dbra d7,.scan
 bra fail
.found:
 rts
bait_rand:
 cmp.w #100,d2
 bne qa_rand
 addq.w #1,qa_roll_calls
 moveq #0,d0
 move.w qa_roll,d0
 tst.w bait_second_accept
 beq.s .done
 clr.w qa_roll
.done:
 rts
bait_probability: dc.w 0
bait_accepted: dc.w 0
bait_second_accept: dc.w 0
bait_max: dc.w 0
bait_frames: dc.w 0
bait_first: dc.l 0
bait_cargo: dc.l 0
'''
    return prefix,''.join(out),tail,names
