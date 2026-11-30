"""Native ejection acceptance, independent radio choice and exact receipts."""
from native_ai_radio import make_suite as fixtures

TEXTS = (
    'Wise move.', 'Smart choice, Commander.', 'Cargo beats a funeral.',
    "Now you're thinking.", "That's more like it.",
    'Your cargo has my attention.', 'A little tribute goes a long way.',
    "I'll take that off your hands.", 'Consider this a short reprieve.',
    "Run while I'm collecting.",
)


def make_suite(root, s):
    prefix, _, tail, _ = fixtures(root, s)
    parts, names = [], []
    emit = parts.append
    call = lambda name: f' jsr ${s[name]:x}\n'

    def eq(value, field, size='w'):
        emit(f' cmp.{size} #{value},{field}\n bne fail\n')

    def case(name, model='krait'):
        names.append(name)
        emit(f' move.w #{len(names)},qa_case\n bsr qa_world\n'
             ' clr.w cr_accept\n clr.w cr_rolls\n'
             ' move.l #$10000000,planet_range(a6)\n'
             ' move.l #2000000,hold+4(a6)\n'
             ' move.b #1,objects+flags(a6)\n'
             ' move.b #1,objects+obj_len+flags(a6)\n'
             ' move.b #1,objects+2*obj_len+flags(a6)\n'
             ' lea objects+3*obj_len(a6),a4\n move.b #1,flags(a4)\n'
             f' move.w #{model},type(a4)\n' + call('create_object') +
             ' move.w #log_attack,logic(a4)\n clr.l target(a4)\n'
             ' bset #angry,flags(a4)\n move.l #1000,zpos(a4)\n'
             ' move.l #1000,obj_range(a4)\n move.l a4,a5\n')

    def roll(index=0):
        seed = ((10 + index - 13849) * pow(25173, -1, 65536)) % 65536
        emit(f' move.w #{seed},ai_comm_seed(a6)\n')
        return seed

    def eject():
        emit(' moveq #1,d0\n' + call('jettison_cargo'))
        eq(1, 'd0')
        emit(' lea objects+3*obj_len(a6),a5\n')

    def count(n):
        eq(n, 'comm_count(a6)'); eq(n, 'qa_beeps')

    hooks = [('comm_now', 'qa_now'), ('comm_arrival_sound', 'qa_beep'),
             ('rand', 'cr_rand')]
    for name, label in hooks:
        addr = s[name]
        emit(f' move.l ${addr:x},qa_saved_{name}\n move.w ${addr+4:x},qa_saved_{name}+4\n'
             f' move.w #$4ef9,${addr:x}\n move.l #{label},${addr+2:x}\n')

    for index, text in enumerate(TEXTS):
        case(f'Accepted real ejection: variant {index+1} arrives before pickup, exact identity and text')
        roll(index); eject(); count(1)
        eq(1, 'cr_rolls'); eq('loot_jettisoned', 'loot_mode(a5)')
        eq('log_loot', 'logic(a5)'); eq(0, 'loot_count(a5)')
        emit(' tst.l loot_target(a5)\n beq fail\n')
        eq(140 + index, 'comm_queue+comm_message(a6)')
        eq(1, 'comm_queue+comm_to_player(a6)')
        eq('comm_hidden', 'comm_queue+comm_sender(a6)', 'l')
        eq('$4a532a00', 'comm_queue+comm_recipient(a6)', 'l')
        eq(50, 'radio_cooldown(a5)')
        label = f'cr_text_{index}'
        tail += f'{label}: dc.b "??-???:JS-042, {text}",0\n even\n'
        emit(' lea comm_queue(a6),a5\n' + call('comm_format') +
             f' lea {label},a0\n lea comm_buffer(a6),a1\n bsr qa_compare\n')

    for index in range(-10, 0):
        case(f'Accepted ejection, silent outcome {index+10}: no retry or friendly greeting while collecting')
        roll(index); eject(); count(0)
        eq('loot_jettisoned', 'loot_mode(a5)'); eq(0, 'radio_cooldown(a5)')
        emit(' move.w #17,pirate_truce(a5)\n')
        seed = roll()
        emit(call('retarget') + call('ai_comm_observe') + call('ai_comm_observe'))
        count(0); eq(seed, 'ai_comm_seed(a6)'); eq(1, 'cr_rolls')

    for index in (-10, 0, 9):
        case(f'Declined cargo never rolls radio, even with cosmetic outcome {index}')
        emit(' move.w #99,cr_accept\n'); seed = roll(index); eject(); count(0)
        eq(seed, 'ai_comm_seed(a6)'); eq(1, 'cr_rolls')
        eq(0, 'loot_mode(a5)'); eq('log_attack', 'logic(a5)'); eq(0, 'target(a5)', 'l')

    case('A recent attack threat does not suppress the independent cargo acknowledgment')
    roll(); emit(call('ai_comm_observe')); count(1); eq(60, 'comm_queue+comm_message(a6)')
    eq(50, 'radio_cooldown(a5)'); roll(9); eject(); count(2)
    eq(149, 'comm_queue+comm_size+comm_message(a6)')

    case('Scrambled player identity stays hidden with an explicit addressed-player flag')
    emit(' move.w #255,scrambled_id(a6)\n'); roll(); eject(); count(1)
    eq('comm_hidden', 'comm_queue+comm_recipient(a6)', 'l'); eq(1, 'comm_queue+comm_to_player(a6)')

    case('Cloaking suppresses the receipt without changing the accepted cargo decision')
    emit(' move.w #1,cloaking_on(a6)\n'); seed = roll(); eject(); count(0)
    eq('loot_jettisoned', 'loot_mode(a5)'); eq(seed, 'ai_comm_seed(a6)')
    emit(' clr.w cloaking_on(a6)\n' + call('ai_comm_observe')); count(0)

    for model in ('ferdelance', 'viper', 'cobra'):
        case(model + ': no distraction or cargo receipt while attacking the player', model)
        seed = roll(); eject(); count(0); eq(0, 'cr_rolls'); eq(seed, 'ai_comm_seed(a6)')
        eq('log_attack', 'logic(a5)'); eq(0, 'loot_mode(a5)')
        if model == 'ferdelance': eq('typ_bounty', 'ship_type(a5)')

    for reason, setup in (
        ('docked', ' move.w #1,docked(a6)\n'),
        ('game over', ' move.w #1,game_over(a6)\n'),
        ('removed', ' bset #remove,flags(a5)\n'),
        ('other loot', ' move.w #loot_encounter,loot_mode(a5)\n'),
        ('fighting again', ' move.w #log_attack,logic(a5)\n'),
    ):
        case('Direct event guard: ' + reason)
        roll(-10); eject(); count(0); emit(setup); seed = roll()
        emit(call('ai_comm_cargo')); count(0); eq(seed, 'ai_comm_seed(a6)')

    case('Cosmetic reply preserves all gameplay RNG streams and pre-radio object bytes')
    roll(-10); eject(); count(0)
    emit(' move.l #$12345678,rseed1(a6)\n move.l #$87654321,random_seed(a6)\n'
         ' move.w #73,comm_seed(a6)\n lea cr_snapshot,a0\n move.l a5,a1\n'
         ' move.w #radio_instance/2-1,d7\ncr_copy:\n move.w (a1)+,(a0)+\n dbra d7,cr_copy\n')
    roll(); emit(call('ai_comm_cargo')); count(1)
    eq('$12345678', 'rseed1(a6)', 'l'); eq('$87654321', 'random_seed(a6)', 'l'); eq(73, 'comm_seed(a6)')
    emit(' lea cr_snapshot,a0\n move.l a5,a1\n move.w #radio_instance/2-1,d7\ncr_compare:\n'
         ' move.w (a1)+,d0\n cmp.w (a0)+,d0\n bne fail\n dbra d7,cr_compare\n')

    for name, _ in hooks:
        addr = s[name]
        emit(f' move.l qa_saved_{name},${addr:x}\n move.w qa_saved_{name}+4,${addr+4:x}\n')
    tail += '''cr_rand:
 cmp.w #100,d2
 bne.s .other
 addq.w #1,cr_rolls
 moveq #0,d0
 move.w cr_accept,d0
 rts
.other:
''' + call('random') + ''' move.w d0,-(sp)
''' + call('random') + ''' lsl.w #8,d0
 or.w (sp)+,d0
 mulu.w d2,d0
 swap d0
 rts
cr_accept: dc.w 0
cr_rolls: dc.w 0
qa_saved_rand: ds.b 6
cr_snapshot: ds.b obj_len
'''
    return prefix, ''.join(parts), tail, names
