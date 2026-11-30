"""Render all new cargo acknowledgments against independently wrapped text."""
from native_ai_radio_render import make_suite as render


def make_suite(root, symbols):
    profiles = [((i,), (True,)) for i in range(140, 150)]
    profiles += [((140, 145, 149), (True, True, True))]
    return render(root, symbols, profiles=profiles)
