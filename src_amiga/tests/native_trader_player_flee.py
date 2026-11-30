"""Player cargo surrender, real weapon paths and mixed-attacker regressions."""
from native_trader_cargo import make_suite as helpers


def make_suite(root, s):
    prefix, _, tail, _ = helpers(root, s)
    out, names = [], []
    emit = out.append
    call = lambda name: ' jsr $'+f'{s[name]:x}\n'
    victim = 'objects+4*obj_len'

    def eq(value, field, size='w'):
        emit(f' cmp.{size} #{value},{field}\n bne fail\n')

    def donor(reg='a5'):
        emit(f' lea {victim}(a6),{reg}\n')

    def spawn(slot, model, z=12000):
        emit(f' lea objects+{slot}*obj_len(a6),a4\n move.w #{model},d0\n'
             f' moveq #0,d4\n moveq #0,d5\n move.l #{z},d6\n bsr qa_create\n')

    def setup(model='anaconda'):
        spawn(4, model)
        emit(' clr.l target(a4)\n move.w #log_attack,logic(a4)\n')

    def case(name):
        names.append(name)
        emit(f' move.w #{len(names)},qa_case\n bsr tc_world\n'+call('comm_reset'))

    def player_hit(power='military_damage'):
        donor()
        emit(' st in_sights(a6)\n move.w #1,hit_check(a6)\n clr.w obj_hit(a6)\n'
             f' move.w #{power},laser_power(a6)\n clr.l this_xpos(a5)\n clr.l this_ypos(a5)\n'
             ' move.l #1000,this_zpos(a5)\n'+call('check_hit'))

    def npc(slot=7, model='krait'):
        spawn(slot, model, 11000)
        emit(f' lea {victim}(a6),a0\n move.l a0,target(a4)\n move.w #log_attack,logic(a4)\n')

    def npc_hit(slot=7):
        emit(f' lea objects+{slot}*obj_len(a6),a5\n moveq #1,d0\n'+call('damage_target'))

    def tick():
        donor(); emit(call('loot_trade_tick'))

    def fleeing(attempts=1):
        donor()
        eq('log_trade_flee', 'logic(a5)')
        eq('trade_player_threat', 'trade_threat(a5)', 'l')
        eq(0, 'trade_serial(a5)', 'l')
        eq('no_target', 'target(a5)', 'l')
        eq(0, 'trade_gate(a5)')
        eq(attempts, 'trade_attempts(a5)')
        eq(0, 'ai_laser(a5)'); eq(0, 'ai_laser_burst(a5)'); eq(0, 'ai_laser_target(a5)', 'l')
        emit(' btst #angry,flags(a5)\n bne fail\n')

    def impact(player=True):
        spawn(8, 'missile', 11990)
        emit(' move.w #'+('log_locked' if player else 'log_ai_missile')+',logic(a4)\n'
             f' lea {victim}(a6),a0\n move.l a0,target(a4)\n clr.w ecm_fitted(a0)\n'
             ' move.w #1,ecm_jammed(a6)\n move.l a4,a5\n'+call('do_locked'))

    def launch(player=True):
        donor('a4')
        if player:
            emit(' move.l a4,target_ptr(a6)\n move.w #2,missile_state(a6)\n'
                 ' move.w #3,equip+missiles(a6)\n'+call('fire_missile'))
        else:
            npc(7)
            emit(' move.l #6000,zpos(a4)\n move.w #1,no_missiles(a4)\n'
                 ' lea objects+7*obj_len(a6),a5\n'+call('launch_missile'))

    r = s['rand']
    emit(f' move.l ${r:x},qa_saved_rand\n move.w ${r+4:x},qa_saved_rand+4\n'
         f' move.w #$4ef9,${r:x}\n move.l #tc_rand,${r+2:x}\n')

    case('Reported Anaconda military hit: successful cargo immediately silences guns and starts player escape')
    setup()
    emit(' move.w #1,ai_laser(a4)\n move.w #9,ai_laser_burst(a4)\n'
         ' move.l #$1234,ai_laser_target(a4)\n')
    player_hit(); tick(); fleeing()
    eq(1, 'tc_rolls'); eq(1, 'obj_ctr+barrel(a6)', 'b')

    case('All 100 player outcomes: exactly 50 drops/escapes, no phantom pirate acceptance roll')
    emit(' clr.w tc_probability\n clr.w tc_successes\npf_probability:\n bsr tc_world\n')
    setup(); emit(' move.w tc_probability,tc_first\n')
    player_hit(1); tick()
    eq(1, 'tc_rolls'); eq(1, 'trade_attempts(a5)')
    emit(' cmp.w #50,tc_probability\n bhs.s pf_no_drop\n addq.w #1,tc_successes\n')
    fleeing(); eq(1, 'obj_ctr+barrel(a6)', 'b')
    emit(' bra.s pf_next\npf_no_drop:\n')
    eq(2, 'trade_gate(a5)'); eq(0, 'obj_ctr+barrel(a6)', 'b')
    emit(' cmp.w #log_trade_flee,logic(a5)\n beq fail\npf_next:\n'
         ' addq.w #1,tc_probability\n cmp.w #100,tc_probability\n blo pf_probability\n')
    eq(50, 'tc_successes')

    for model, limit in (('cobra_mk1', 3), ('cobra', 5), ('python', 6), ('anaconda', 8)):
        case(model+': each player-funded escape rearms, but lifetime budget remains enforced')
        setup(model)
        for index in range(limit):
            player_hit(1); tick(); fleeing(index+1)
            emit(' bsr tc_find\n bset #remove,flags(a4)\n'+call('remove_objects'))
        player_hit(1); tick()
        eq(limit, 'trade_attempts(a5)'); eq(limit, 'tc_rolls'); eq(0, 'obj_ctr+barrel(a6)', 'b')
        emit(' cmp.w #log_trade_flee,logic(a5)\n beq fail\n')

    case('A declined player roll remains spent across repeated hits and ordinary cruising')
    setup(); emit(' move.w #99,tc_first\n'); player_hit(1); tick()
    for _ in range(3):
        player_hit(1); tick()
    eq(1, 'trade_attempts(a5)'); eq(1, 'tc_rolls'); eq(2, 'trade_gate(a5)')

    case('Full pool: no actual drop means no escape or reset')
    setup(); player_hit(1)
    emit(' lea objects+3*obj_len(a6),a0\n moveq #max_objects-4,d7\npf_fill:\n'
         ' bset #in_use,flags(a0)\n lea obj_len(a0),a0\n dbra d7,pf_fill\n')
    tick(); eq(2, 'trade_gate(a5)'); eq(0, 'obj_ctr+barrel(a6)', 'b')
    emit(' cmp.w #log_trade_flee,logic(a5)\n beq fail\n bclr #in_use,objects+5*obj_len+flags(a6)\n')
    player_hit(1); tick(); eq(1, 'tc_rolls')

    for model in ('ferdelance', 'viper', 'krait', 'thargoid', 'thargon', 'shuttle', 'transporter'):
        case(model+': player damage does not grant trader surrender to other factions or passive ships')
        setup(model); player_hit(1); tick()
        eq(0, 'trade_attempts(a5)'); eq(0, 'tc_rolls')
        emit(' cmp.w #log_trade_flee,logic(a5)\n beq fail\n')

    for player in (True, False):
        case(('Player' if player else 'AI')+' missile impact is attributed before the missile becomes an explosion')
        setup(); impact(player); tick()
        if player: fleeing()
        else:
            eq(2, 'trade_gate(a5)')
            emit(' cmp.w #log_trade_flee,logic(a5)\n beq fail\n')
        eq(1, 'tc_rolls')

    for player in (True, False):
        case(('Player' if player else 'AI')+' successful missile launch ends escape without rolling; impact queues next attempt')
        setup(); player_hit(1); tick(); fleeing()
        launch(player); donor()
        emit(' cmp.w #log_trade_flee,logic(a5)\n beq fail\n')
        eq(0, 'trade_gate(a5)'); eq(1, 'tc_rolls'); eq(1, 'trade_attempts(a5)')
        impact(player); donor(); eq(1, 'trade_gate(a5)')
        emit(' move.w #99,tc_second\n move.w #99,tc_third\n'); tick()
        eq(2, 'trade_attempts(a5)'); eq(2, 'tc_rolls'); eq(2, 'trade_gate(a5)')

    for first_player in (True, False):
        case(('Player then AI' if first_player else 'AI then player')+': coalesced hits retain the first queued decision origin')
        setup(); npc()
        emit(' move.w #99,tc_second\n')
        if first_player: player_hit(1); npc_hit()
        else: npc_hit(); player_hit(1)
        tick()
        if first_player: fleeing()
        else:
            eq(2, 'trade_gate(a5)')
            emit(' cmp.w #log_trade_flee,logic(a5)\n beq fail\n')
        eq(1, 'trade_attempts(a5)'); eq(2, 'tc_rolls')

    for attacker in ('player', 'same pirate', 'other pirate'):
        case(attacker+': a new laser hit after player escape breaks peace and queues exactly one next decision')
        setup(); npc(); emit(' move.w #99,tc_second\n')
        player_hit(1); tick(); fleeing()
        if attacker=='player': player_hit(1)
        elif attacker=='same pirate': npc_hit()
        else: npc(9, 'mamba'); npc_hit(9)
        donor(); eq(1, 'trade_gate(a5)')
        emit(' cmp.w #log_trade_flee,logic(a5)\n beq fail\n move.w #99,tc_third\n')
        tick(); eq(2, 'trade_attempts(a5)'); eq(3, 'tc_rolls'); eq(2, 'trade_gate(a5)')

    case('Player-triggered offer still allows an attacking pirate to reserve the barrel normally')
    setup(); npc(); player_hit(1); tick(); donor()
    eq('log_trade_flee', 'logic(a5)'); eq(0, 'trade_gate(a5)')
    emit(' lea objects+7*obj_len(a6),a0\n cmpa.l trade_threat(a5),a0\n bne fail\n')
    eq('log_loot', 'objects+7*obj_len+logic(a6)')
    npc(9, 'viper')
    emit(' lea objects+9*obj_len(a6),a5\n move.w #9,this_obj(a6)\n'
         ' move.w #9,retarget_slot(a6)\n'+call('retarget'))
    eq('log_attack', 'logic(a5)')
    emit(' lea objects+7*obj_len(a6),a0\n cmpa.l target(a5),a0\n bne fail\n')

    for reverse in (False, True):
        case(('Facing away' if not reverse else 'Facing the player')+': escape stays peaceful and actually increases separation')
        setup()
        if reverse: emit(' move.w #-unit,x_vector+i(a4)\n move.w #-unit,z_vector+k(a4)\n')
        player_hit(1); tick(); fleeing()
        emit(' move.w #4,this_obj(a6)\n move.w #4,retarget_slot(a6)\n'
             ' move.w #512,tc_frames\npf_fly_'+str(int(reverse))+':\n'+call('retarget')+
             call('do_logic')+call('orthogonal')+call('move')+
             ' subq.w #1,tc_frames\n bne pf_fly_'+str(int(reverse))+'\n')
        fleeing(); eq(1, 'tc_rolls')
        emit(' cmp.l #12000,zpos(a5)\n bls fail\n')

    case('Player origin is recalculated after movement; coincident positions never dereference the sentinel')
    setup(); player_hit(1); tick(); fleeing()
    emit(' clr.l xpos(a5)\n clr.l ypos(a5)\n clr.l zpos(a5)\n'+call('do_logic'))
    fleeing()
    emit(' move.l #-12000,zpos(a5)\n move.w #512,tc_frames\npf_behind:\n'+
         call('do_logic')+call('orthogonal')+call('move')+
         ' subq.w #1,tc_frames\n bne pf_behind\n cmp.l #-12000,zpos(a5)\n bge fail\n')
    fleeing()

    case('Removing/recreating a player-fleeing trader clears pending attribution and lifetime attempts')
    setup(); player_hit(1); tick(); fleeing()
    emit(' bset #remove,flags(a5)\n'+call('remove_objects'))
    setup(); eq(0, 'trade_attempts(a4)'); eq(0, 'trade_threat(a4)', 'l'); eq(0, 'trade_gate(a4)')

    emit(f' move.l qa_saved_rand,${r:x}\n move.w qa_saved_rand+4,${r+4:x}\n')
    return prefix, ''.join(out), tail, names
