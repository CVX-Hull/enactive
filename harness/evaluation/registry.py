"""Game selection for evaluation, presentation, and the shared knowledge namespace."""
from importlib import import_module

DEFAULT_BINDING = 'cdda'
BINDINGS = {DEFAULT_BINDING: ('harness.evaluation.cdda', 'CddaBinding')}


def binding_type(name):
    try:
        module, attribute = BINDINGS[name]
    except KeyError:
        raise ValueError(f'Unknown binding {name!r}; available: {", ".join(sorted(BINDINGS))}') from None
    return getattr(import_module(module), attribute)


def load_binding(name):
    return binding_type(name)()
