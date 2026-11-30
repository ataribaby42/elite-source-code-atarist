"""Aligned salvage floor, unchanged turning speed and original distance scaling."""
from native_pirate_loot import make_suite as helpers

MODELS = (('adder', 19), ('boa', 19), ('moray', 20), ('gecko', 24),
          ('krait', 24), ('mamba', 25), ('sidewinder', 29), ('asp', 31), ('wolf', 30))


def make_suite(root, s):
    prefix, _, tail, _ = helpers(root, s)
    out, names = [], []
    emit = out.append
    call = lambda n: f' jsr ${s[n]:x}\n'

    def eq(value, field, size='w'):
        emit(f' cmp.{size} #{value},{field}\n bne fail\n')

    def case(name, model='krait', mode='loot_encounter', distance=2000):
        names.append(name)
        emit(f' move.w #{len(names)},qa_case\n bsr qa_world\n'
             ' lea objects+3*obj_len(a6),a4\n'
             f' move.w #{model},d0\n moveq #0,d4\n moveq #0,d5\n move.l #10000,d6\n bsr qa_create\n'
             f' move.w #{mode},loot_mode(a4)\n'
             ' move.w vel_max(a4),velocity(a4)\n'
             ' lea objects+5*obj_len(a6),a4\n move.w #barrel,d0\n'
             f' move.l #{10000+distance},d6\n bsr qa_create\n'
             ' lea objects+3*obj_len(a6),a5\n' + call('loot_claim'))

    for model, maximum in MODELS:
        for mode in ('loot_encounter', 'loot_wreck', 'loot_jettisoned'):
            for direction, distance in (('forward near', 256), ('forward far', 2000), ('behind', -2000)):
                case(f'{model}/{mode}: {direction}, exact native speed and preserved hull maximum', model, mode, distance)
                eq(maximum, 'vel_max(a5)')
                eq(maximum//5, 'velocity(a5)')
                emit(call('do_loot'))
                eq(6 if distance > 0 else min(maximum//5, 4), 'velocity(a5)')
                eq(maximum, 'vel_max(a5)'); eq(mode, 'loot_mode(a5)')
                emit(' tst.w on_course(a5)\n' + (' beq fail\n' if distance > 0 else ' bne fail\n'))
                emit(' btst #remove,objects+5*obj_len+flags(a6)\n bne fail\n')

    for maximum, distance, expected in ((40, 256, 8), (40, 2000, 8),
                                        (100, 256, 16), (100, 2000, 20)):
        case(f'Higher limit {maximum}, distance {distance}: retains computed speed {expected}', distance=distance)
        emit(f' move.w #{maximum},vel_max(a5)\n' + call('do_loot'))
        eq(expected, 'velocity(a5)'); eq(maximum, 'vel_max(a5)')

    for model, maximum in MODELS:
        case(model + ': losing alignment reapplies the old turning speed on the next step', model)
        emit(call('do_loot')); eq(6, 'velocity(a5)')
        emit(' move.l #8000,objects+5*obj_len+zpos(a6)\n' + call('do_loot'))
        eq(min(maximum//5, 4), 'velocity(a5)'); eq(maximum, 'vel_max(a5)')

    for model in ('adder', 'wolf'):
        case(model + ': actual pursuit catches moving cargo and returns to combat', model, 'loot_jettisoned', 1000)
        emit(' move.w #2,objects+5*obj_len+velocity(a6)\n'
             ' move.w #2,objects+5*obj_len+vel_max(a6)\n'
             ' clr.w qa_frames\n bsr qa_pursue\n'
             ' lea objects+3*obj_len(a6),a5\n')
        eq(1, 'loot_count(a5)'); eq(0, 'loot_mode(a5)')
        emit(' move.w #3,this_obj(a6)\n move.w #3,retarget_slot(a6)\n' + call('retarget'))
        eq('log_attack', 'logic(a5)'); eq(0, 'target(a5)', 'l')

    return prefix, ''.join(out), tail, names
