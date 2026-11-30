"""NPC cargo replies use normal recipient text, without player highlighting."""
from native_ai_radio_render import make_suite as render


def make_suite(root, symbols):
    profiles = [((i,), (False,)) for i in range(140, 150)]
    profiles += [((140, 145, 149), (False, True, False))]
    return render(root, symbols, profiles=profiles)
