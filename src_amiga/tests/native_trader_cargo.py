"""Real damage, cargo escape resets, trader lifetime limits and escape safety."""
from native_pirate_loot import make_suite as helpers


def make_suite(root, s):
    prefix, _, tail, _ = helpers(root, s)
    out, names = [], []
    emit = out.append
    call = lambda n: f' jsr ${s[n]:x}\n'

    def eq(value, field, size='w'):
        emit(f' cmp.{size} #{value},{field}\n bne fail\n')

    def case(name):
        names.append(name)
        emit(f' move.w #{len(names)},qa_case\n bsr tc_world\n')

    def spawn(slot, model, z):
        emit(f' lea objects+{slot}*obj_len(a6),a4\n move.w #{model},d0\n'
             f' moveq #0,d4\n moveq #0,d5\n move.l #{z},d6\n bsr qa_create\n')

    def setup(model='cobra'):
        spawn(3, 'krait', 11000)
        emit(' lea objects+4*obj_len(a6),a0\n move.l a0,target(a4)\n move.w #log_attack,logic(a4)\n')
        spawn(4, model, 12000)
        emit(' lea objects+3*obj_len(a6),a0\n move.l a0,target(a4)\n move.w #log_attack,logic(a4)\n')

    def donor():
        emit(' lea objects+4*obj_len(a6),a5\n')

    def hit(slot=3, power=1):
        emit(f' lea objects+{slot}*obj_len(a6),a5\n move.w #{power},d0\n' + call('damage_target'))

    def player_hit():
        donor()
        emit(' st in_sights(a6)\n move.w #1,hit_check(a6)\n clr.w obj_hit(a6)\n'
             ' move.w #1,laser_power(a6)\n clr.l this_xpos(a5)\n clr.l this_ypos(a5)\n'
             ' move.l #1000,this_zpos(a5)\n' + call('check_hit'))

    def tick():
        donor(); emit(call('loot_trade_tick'))

    def accepted():
        eq('log_trade_flee', 'objects+4*obj_len+logic(a6)')
        eq(0, 'objects+4*obj_len+trade_gate(a6)')
        eq('loot_jettisoned', 'objects+3*obj_len+loot_mode(a6)')
        eq('log_loot', 'objects+3*obj_len+logic(a6)')

    r = s['rand']
    emit(f' move.l ${r:x},qa_saved_rand\n move.w ${r+4:x},qa_saved_rand+4\n'
         f' move.w #$4ef9,${r:x}\n move.l #tc_rand,${r+2:x}\n')

    case('All 100 trader outcomes: exactly 50 drops, only acceptance rearms the gate')
    emit(' clr.w tc_probability\n clr.w tc_successes\ntc_probability_loop:\n bsr tc_world\n')
    setup(); emit(' move.w tc_probability,tc_first\n'); hit(); tick()
    eq(1, 'trade_attempts(a5)')
    emit(' cmp.w #50,tc_probability\n bhs.s tc_no_drop\n addq.w #1,tc_successes\n')
    accepted(); eq(2, 'tc_rolls'); eq(1, 'obj_ctr+barrel(a6)', 'b')
    emit(' bra.s tc_next_probability\ntc_no_drop:\n')
    eq(1, 'tc_rolls'); eq(2, 'trade_gate(a5)'); eq(0, 'obj_ctr+barrel(a6)', 'b')
    emit('tc_next_probability:\n addq.w #1,tc_probability\n cmp.w #100,tc_probability\n blo tc_probability_loop\n')
    eq(50, 'tc_successes')

    case('All 100 pirate outcomes: exactly 50 accept an actual trader container')
    emit(' clr.w tc_probability\n clr.w tc_successes\ntc_accept_loop:\n bsr tc_world\n')
    setup(); emit(' move.w tc_probability,tc_second\n'); hit(); tick()
    eq(1, 'obj_ctr+barrel(a6)', 'b'); eq(2, 'tc_rolls'); eq(1, 'trade_attempts(a5)')
    emit(' cmp.w #50,tc_probability\n bhs.s tc_declined\n addq.w #1,tc_successes\n')
    accepted()
    emit(' bra.s tc_next_accept\ntc_declined:\n')
    eq('log_attack', 'logic(a5)'); eq(2, 'trade_gate(a5)')
    emit('tc_next_accept:\n addq.w #1,tc_probability\n cmp.w #100,tc_probability\n blo tc_accept_loop\n')
    eq(50, 'tc_successes')

    for drop, accept in ((99, 0), (0, 99)):
        case(f'First outcome {drop}/{accept}: repeated hits, other attackers and cruise cannot rearm')
        setup(); emit(f' move.w #{drop},tc_first\n move.w #{accept},tc_second\n')
        hit(); tick(); eq(2, 'trade_gate(a5)')
        emit(' clr.w tc_first\n clr.w tc_second\n')
        for _ in range(3): hit(); tick()
        player_hit(); tick()
        emit(' move.w #log_cruise,logic(a5)\n'); player_hit(); tick()
        eq(1, 'trade_attempts(a5)'); eq(1 if drop else 2, 'tc_rolls')
        eq(0 if drop else 1, 'obj_ctr+barrel(a6)', 'b')

    case('Multiple survived hits before one AI turn coalesce into one decision')
    setup()
    for _ in range(4): hit()
    eq(1, 'objects+4*obj_len+trade_gate(a6)'); eq(0, 'tc_rolls')
    tick(); accepted(); eq(1, 'trade_attempts(a5)'); eq(2, 'tc_rolls')

    for model, limit in (('cobra_mk1', 3), ('cobra', 5), ('python', 6), ('anaconda', 8)):
        case(f'{model}: exactly {limit} accepted phases, subsequent hits never exceed its lifetime budget')
        setup(model)
        for index in range(limit):
            # Isolate the trader's budget from the pirate's independent four-barrel capacity.
            emit(' clr.w objects+3*obj_len+loot_count(a6)\n'
                 ' lea objects+4*obj_len(a6),a0\n move.l a0,objects+3*obj_len+target(a6)\n'
                 ' move.w #log_attack,objects+3*obj_len+logic(a6)\n')
            hit(); tick(); accepted(); eq(index+1, 'trade_attempts(a5)')
            emit(' bsr tc_find\n move.l #11030,zpos(a4)\n clr.l xpos(a4)\n clr.l ypos(a4)\n'
                 ' lea objects+3*obj_len(a6),a5\n' + call('do_loot') + call('remove_objects'))
            eq(0, 'objects+3*obj_len+loot_mode(a6)')
            emit(' btst #angry,objects+3*obj_len+flags(a6)\n bne fail\n')
        emit(' lea objects+4*obj_len(a6),a0\n move.l a0,objects+3*obj_len+target(a6)\n'
             ' move.w #log_attack,objects+3*obj_len+logic(a6)\n')
        hit(); tick(); eq(limit, 'trade_attempts(a5)'); eq(limit*2, 'tc_rolls')
        eq(0, 'obj_ctr+barrel(a6)', 'b')

    for model in ('ferdelance', 'viper', 'sidewinder', 'boa', 'adder', 'krait', 'thargoid', 'thargon', 'shuttle', 'transporter', 'worm', 'cougar', 'constr'):
        case(model + ': its real faction/model never receives a trader offer budget')
        setup(model); hit(); tick(); eq(0, 'trade_attempts(a5)'); eq(0, 'trade_gate(a5)')
        eq(0, 'tc_rolls'); eq(0, 'obj_ctr+barrel(a6)', 'b')

    for name, change, power in (
        ('zero damage', '', 0), ('invincible', ' bset #invincible,flags(a4)\n', 1),
        ('lethal', ' clr.w ai_front(a4)\n clr.w ai_aft(a4)\n move.w #1,health(a4)\n', 255),
        ('launch', ' move.w #log_launch,logic(a4)\n', 1),
        ('docking', ' move.w #log_docking,logic(a4)\n', 1),
        ('abandoned', ' move.w #log_abandoned,logic(a4)\n move.w #act_nothing,attack_type(a4)\n', 1),
    ):
        case(name + ': no queued decision from the direct real damage path')
        setup(); emit(change + f' suba.l a0,a0\n move.w #{power},d0\n' + call('ship_ai_damage'))
        eq(0, 'trade_gate(a4)'); eq(0, 'tc_rolls')

    case('Player laser alone: an actual drop starts escape without requiring an AI acceptance')
    setup(); emit(' clr.l objects+3*obj_len+target(a6)\n')
    player_hit(); tick(); eq(1, 'trade_attempts(a5)'); eq(0, 'trade_gate(a5)')
    eq(1, 'tc_rolls'); eq(1, 'obj_ctr+barrel(a6)', 'b')
    eq('log_trade_flee', 'logic(a5)'); eq('trade_player_threat', 'trade_threat(a5)', 'l')

    for attacker in ('same pirate', 'another pirate', 'player'):
        case(attacker + ': first new hit breaks accepted escape and permits exactly the next decision')
        setup(); hit(); tick(); accepted()
        if attacker == 'same pirate':
            emit(' lea objects+4*obj_len(a6),a0\n move.l a0,objects+3*obj_len+target(a6)\n')
            hit()
        elif attacker == 'another pirate':
            spawn(7, 'mamba', 12500)
            emit(' lea objects+4*obj_len(a6),a0\n move.l a0,target(a4)\n move.w #log_attack,logic(a4)\n')
            hit(7)
        else: player_hit()
        eq(1, 'objects+4*obj_len+trade_gate(a6)')
        emit(' cmp.w #log_trade_flee,objects+4*obj_len+logic(a6)\n beq fail\n'
             ' move.w #99,tc_first\n move.w #99,tc_second\n move.w #99,tc_third\n')
        tick(); eq(2, 'trade_attempts(a5)'); eq(2, 'trade_gate(a5)')
        eq(3, 'tc_rolls')

    case('A missile already in flight interrupts escape on impact and queues the next decision')
    setup(); hit(); tick(); accepted()
    spawn(7, 'missile', 11990)
    emit(' move.w #log_ai_missile,logic(a4)\n lea objects+4*obj_len(a6),a0\n'
         ' move.l a0,target(a4)\n clr.w ecm_fitted(a0)\n move.w #1,ecm_jammed(a6)\n'
         ' move.l a4,a5\n' + call('do_locked'))
    eq(1, 'objects+4*obj_len+trade_gate(a6)')
    emit(' cmp.w #log_trade_flee,objects+4*obj_len+logic(a6)\n beq fail\n')

    case('Accepted escape persists across retarget turns, stops firing and increases separation')
    setup(); emit(' move.w #1,ai_laser(a4)\n move.w #9,ai_laser_burst(a4)\n')
    hit(); donor(); emit(call('do_logic')); accepted()
    eq(0, 'ai_laser(a5)'); eq(0, 'ai_laser_burst(a5)'); eq('no_target', 'target(a5)', 'l')
    emit(' move.w #4,this_obj(a6)\n move.w #4,retarget_slot(a6)\n move.w #64,tc_frames\ntc_flee_loop:\n' +
         call('retarget') + call('do_logic') + call('orthogonal') + call('move') +
         ' subq.w #1,tc_frames\n bne tc_flee_loop\n cmp.l #12500,zpos(a5)\n blo fail\n')
    eq('log_trade_flee', 'logic(a5)'); eq('no_target', 'target(a5)', 'l'); eq(1, 'trade_attempts(a5)')

    for event in ('removed', 'recycled', 'coincident'):
        case(event + ' escape reference: keeps flying without dereferencing a different lifetime')
        setup(); hit(); tick(); accepted()
        if event == 'removed': emit(' bset #remove,objects+3*obj_len+flags(a6)\n')
        elif event == 'recycled': emit(' lea objects+3*obj_len(a6),a4\n' + call('create_object'))
        else: emit(' move.l #12000,objects+3*obj_len+zpos(a6)\n')
        donor(); emit(call('do_logic')); eq('log_trade_flee', 'logic(a5)')
        eq('no_target', 'target(a5)', 'l')

    case('Full pool consumes one decision without cargo/accounting changes and cannot retry after a slot opens')
    setup(); hit()
    emit(' lea objects+5*obj_len(a6),a0\n moveq #max_objects-6,d7\ntc_fill:\n'
         ' bset #in_use,flags(a0)\n lea obj_len(a0),a0\n dbra d7,tc_fill\n')
    tick(); eq(1, 'trade_attempts(a5)'); eq(2, 'trade_gate(a5)'); eq(0, 'obj_ctr+barrel(a6)', 'b')
    emit(' bclr #in_use,objects+5*obj_len+flags(a6)\n'); hit(); tick(); eq(1, 'tc_rolls')

    case('Copied/recreated trader receives a fresh budget and no stale escape reference')
    setup(); hit(); tick(); accepted()
    donor(); emit(' lea objects+8*obj_len(a6),a4\n' + call('copy_object') + call('create_object'))
    eq(0, 'trade_attempts(a4)'); eq(0, 'trade_gate(a4)'); eq(0, 'trade_threat(a4)', 'l'); eq(0, 'trade_serial(a4)', 'l')

    case('A Viper still targets an accepting pirate and player-offer behavior remains distinct')
    setup(); hit(); tick(); accepted(); spawn(7, 'viper', 11200)
    emit(' move.l a4,a5\n move.w #7,this_obj(a6)\n move.w #7,retarget_slot(a6)\n' + call('retarget'))
    eq('log_attack', 'logic(a5)')
    emit(' lea objects+3*obj_len(a6),a0\n cmpa.l target(a5),a0\n bne fail\n')

    for first_accept in (0,99):
        case(f'Two attackers: first acceptance {first_accept}, one reservation and the correct escape reference')
        setup(); spawn(7,'mamba',12500)
        emit(' lea objects+4*obj_len(a6),a0\n move.l a0,target(a4)\n move.w #log_attack,logic(a4)\n'
             f' move.w #{first_accept},tc_second\n')
        hit(); tick(); donor()
        owner=3 if first_accept==0 else 7
        other=7 if first_accept==0 else 3
        emit(f' lea objects+{owner}*obj_len(a6),a0\n cmpa.l trade_threat(a5),a0\n bne fail\n')
        eq('log_loot',f'objects+{owner}*obj_len+logic(a6)')
        eq('log_attack',f'objects+{other}*obj_len+logic(a6)')
        eq(2 if first_accept==0 else 3,'tc_rolls'); eq(1,'obj_ctr+barrel(a6)','b')
        emit(' bsr tc_find\n cmpa.l loot_owner(a4),a0\n bne fail\n')

    for why,change in (
        ('already collecting',' move.w #loot_wreck,objects+3*obj_len+loot_mode(a6)\n'),
        ('full cargo capacity',' move.w #loot_capacity,objects+3*obj_len+loot_count(a6)\n'),
        ('attacking player',' clr.l objects+3*obj_len+target(a6)\n'),
        ('outside offer range',' move.l #4000,objects+3*obj_len+zpos(a6)\n'),
    ):
        case(why+': excluded pirate gets no acceptance roll')
        setup(); hit(); emit(change); tick()
        eq(1,'tc_rolls'); eq(1,'obj_ctr+barrel(a6)','b'); eq(2,'trade_gate(a5)')
        emit(' cmp.w #log_trade_flee,logic(a5)\n beq fail\n')

    for model in ('cobra_mk1','cobra','python','anaconda'):
        case(model+': physical drop retains position safety, ordinary cargo, drift 1..2 and accounting')
        setup(model)
        emit(' move.w no_canisters(a4),tc_canisters\n move.l cash(a6),tc_cash\n'
             ' move.w police_record(a6),tc_record\n move.w obj_rad(a4),tc_radius\n')
        hit(); tick(); emit(' bsr tc_find\n')
        eq('barrel','type(a4)'); eq('log_twisting','logic(a4)')
        emit(' cmp.w #refugees,cargo_type(a4)\n bhs fail\n move.w velocity(a4),d0\n'
             ' cmp.w #1,d0\n blo fail\n cmp.w #2,d0\n bhi fail\n cmp.w vel_max(a4),d0\n bne fail\n'
             ' move.l #12000,d0\n sub.l zpos(a4),d0\n moveq #0,d1\n move.w tc_radius,d1\n'
             ' add.w #128,d1\n cmp.l d1,d0\n bne fail\n'
             ' move.w tc_canisters,d0\n beq.s tc_remaining_'+model+'\n subq.w #1,d0\ntc_remaining_'+model+':\n'
             ' cmp.w objects+4*obj_len+no_canisters(a6),d0\n bne fail\n'
             ' move.l tc_cash,d0\n cmp.l cash(a6),d0\n bne fail\n'
             ' move.w tc_record,d0\n cmp.w police_record(a6),d0\n bne fail\n')
        eq(0,'cargo_mass(a4)','l')

    for model in ('sidewinder','boa','ferdelance'):
        case(model+': even a forced trader role cannot accidentally enable a budget')
        setup(model); emit(' move.w #typ_trader,ship_type(a4)\n'); hit(); tick()
        eq(0,'tc_rolls'); eq(0,'trade_attempts(a5)'); eq(0,'trade_gate(a5)')

    for end in ('destroyed','abandoned'):
        case(end+': damage queued earlier in the frame cannot create a live-trader offer')
        setup(); hit(); donor(); emit(' move.l a5,a4\n')
        if end=='destroyed':emit(' st npc_kill(a6)\n'+call('explode_object')+' clr.w npc_kill(a6)\n')
        else:emit(' move.w #log_abandoned,logic(a4)\n move.w #act_nothing,attack_type(a4)\n')
        tick(); eq(0,'tc_rolls'); eq(0,'obj_ctr+barrel(a6)','b')

    case('Removing the donor and reusing its exact slot resets attempts and the acceptance gate')
    setup(); hit(); tick(); donor()
    emit(' bset #remove,flags(a5)\n'+call('remove_objects'))
    spawn(4,'cobra',12000)
    eq(0,'trade_attempts(a4)'); eq(0,'trade_gate(a4)'); eq(0,'trade_threat(a4)','l')

    case('An escape outside scanner range is reclaimed without score or extra cargo')
    setup(); hit(); tick(); donor()
    emit(' move.l #radar_range+1,obj_range(a5)\n'+call('do_logic')+' btst #remove,flags(a5)\n beq fail\n')
    eq(1,'obj_ctr+barrel(a6)','b'); eq(2,'tc_rolls')

    emit(f' move.l qa_saved_rand,${r:x}\n move.w qa_saved_rand+4,${r+4:x}\n')
    tail += '''tc_world:
 bsr qa_world
 clr.w docked(a6)
 clr.w game_over(a6)
 clr.w ecm_jammed(a6)
 clr.w tc_rolls
 clr.w tc_first
 clr.w tc_second
 clr.w tc_third
 rts
tc_find:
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
tc_rand:
 cmp.w #100,d2
 bne qa_rand
 addq.w #1,tc_rolls
 moveq #0,d0
 move.w tc_first,d0
 cmp.w #1,tc_rolls
 beq.s .done
 move.w tc_second,d0
 cmp.w #2,tc_rolls
 beq.s .done
 move.w tc_third,d0
.done:
 rts
tc_first: dc.w 0
tc_second: dc.w 0
tc_third: dc.w 0
tc_rolls: dc.w 0
tc_probability: dc.w 0
tc_successes: dc.w 0
tc_frames: dc.w 0
tc_canisters: dc.w 0
tc_radius: dc.w 0
tc_cash: dc.l 0
tc_record: dc.w 0
'''
    return prefix, ''.join(out), tail, names
