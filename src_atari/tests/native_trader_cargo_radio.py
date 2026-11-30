"""NPC cargo acknowledgment identities, independent chance and receipt snapshots."""
from native_trader_cargo import make_suite as helpers
from native_pirate_distraction_radio import TEXTS


def make_suite(root, s):
    prefix, _, tail, _ = helpers(root, s)
    out, names = [], []
    emit = out.append
    call = lambda n: f' jsr ${s[n]:x}\n'
    def eq(v, f, size='w'): emit(f' cmp.{size} #{v},{f}\n bne fail\n')
    def case(name):
        names.append(name)
        emit(f' move.w #{len(names)},qa_case\n bsr tc_world\n'
             ' lea objects+3*obj_len(a6),a4\n move.w #krait,d0\n'
             ' moveq #0,d4\n moveq #0,d5\n move.l #11000,d6\n bsr qa_create\n'
             ' lea objects+4*obj_len(a6),a0\n move.l a0,target(a4)\n move.w #log_attack,logic(a4)\n'
             ' lea objects+4*obj_len(a6),a4\n move.w #cobra,d0\n move.l #12000,d6\n bsr qa_create\n'
             ' move.l #$41420300,registration_id(a4)\n'
             ' lea objects+3*obj_len(a6),a0\n move.l a0,target(a4)\n move.w #log_attack,logic(a4)\n'
             ' lea objects+3*obj_len(a6),a5\n moveq #1,d0\n' + call('damage_target') +
             call('comm_reset') + ' clr.w tr_beeps\n move.l #$4a532a00,player_registration(a6)\n')
    def roll(i):
        seed=((10+i-13849)*pow(25173,-1,65536))%65536
        emit(f' move.w #{seed},ai_comm_seed(a6)\n')
        return seed
    def tick(): emit(' lea objects+4*obj_len(a6),a5\n'+call('loot_trade_tick'))
    def count(n): eq(n,'comm_count(a6)'); eq(n,'tr_beeps')
    hooks=(('rand','tc_rand'),('comm_now','tr_now'),('comm_arrival_sound','tr_beep'))
    for n,label in hooks:
        addr=s[n]
        emit(f' move.l ${addr:x},qa_saved_{n}\n move.w ${addr+4:x},qa_saved_{n}+4\n'
             f' move.w #$4ef9,${addr:x}\n move.l #{label},${addr+2:x}\n')

    for i,text in enumerate(TEXTS):
        case(f'NPC variant {i+1}: existing text, anonymous pirate, actual trader recipient, no player flag')
        emit(' move.w #50,objects+3*obj_len+radio_cooldown(a6)\n')
        roll(i); tick(); count(1)
        eq(140+i,'comm_queue+comm_message(a6)')
        eq('comm_hidden','comm_queue+comm_sender(a6)','l')
        eq('$41420300','comm_queue+comm_recipient(a6)','l')
        eq(0,'comm_queue+comm_to_player(a6)')
        eq(50,'objects+3*obj_len+radio_cooldown(a6)')
        eq('log_trade_flee','logic(a5)'); eq(0,'trade_gate(a5)')
        eq(2,'tc_rolls')
        tail+=f'tr_text_{i}: dc.b "??-???:AB-003, {text}",0\n even\n'
        emit(' lea objects+4*obj_len(a6),a4\n move.l #$58590700,registration_id(a4)\n'
             ' lea comm_queue(a6),a5\n'+call('comm_format')+
             f' lea tr_text_{i},a0\n lea comm_buffer(a6),a1\n bsr tr_compare\n')

    for i in range(-10,0):
        case(f'Silent NPC outcome {i+10}: acceptance and escape work without a repeated reply')
        roll(i); tick(); count(0); eq('log_trade_flee','logic(a5)')
        seed=roll(0)
        emit(' lea objects+3*obj_len(a6),a5\n move.w #17,pirate_truce(a5)\n'+call('ai_comm_observe')+call('ai_comm_observe'))
        count(0); eq(seed,'ai_comm_seed(a6)'); eq(2,'tc_rolls')

    for first,second in ((99,0),(0,99)):
        case(f'No accepted cargo ({first}/{second}): no cargo reply or cosmetic draw')
        emit(f' move.w #{first},tc_first\n move.w #{second},tc_second\n')
        seed=roll(0); tick(); count(0); eq(seed,'ai_comm_seed(a6)')

    case('Cloaking suppresses only the receipt, preserving the accepted AI transaction')
    emit(' move.w #1,cloaking_on(a6)\n'); seed=roll(0); tick(); count(0)
    eq(seed,'ai_comm_seed(a6)'); eq('log_trade_flee','logic(a5)'); eq(2,'tc_rolls')

    case('Direct NPC reply preserves gameplay RNG, identities and the donor cooldown')
    emit(' lea objects+3*obj_len(a6),a5\n move.w #loot_jettisoned,loot_mode(a5)\n'
         ' move.w #log_loot,logic(a5)\n lea objects+4*obj_len(a6),a4\n'
         ' move.w #7,radio_cooldown(a4)\n move.l #$12345678,rseed1(a6)\n'
         ' move.l #$87654321,random_seed(a6)\n move.w #73,comm_seed(a6)\n')
    roll(0); emit(call('ai_comm_cargo_trader')); count(1)
    eq('$12345678','rseed1(a6)','l'); eq('$87654321','random_seed(a6)','l'); eq(73,'comm_seed(a6)')
    eq(7,'radio_cooldown(a4)'); eq(50,'radio_cooldown(a5)'); eq('$41420300','registration_id(a4)','l')

    for n,_ in hooks:
        addr=s[n]
        emit(f' move.l qa_saved_{n},${addr:x}\n move.w qa_saved_{n}+4,${addr+4:x}\n')
    tail+='''tr_now:
 moveq #0,d0
 rts
tr_beep:
 addq.w #1,tr_beeps
 rts
tr_compare:
 move.b (a0)+,d0
 cmp.b (a1)+,d0
 bne fail
 tst.b d0
 bne.s tr_compare
 rts
tr_beeps: dc.w 0
qa_saved_comm_now: ds.b 6
qa_saved_comm_arrival_sound: ds.b 6
'''
    return prefix,''.join(out),tail,names
