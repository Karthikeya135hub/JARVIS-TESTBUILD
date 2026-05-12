# J.A.R.V.I.S. Plugins Package
_REGISTRY: dict = {}

def register(name: str, plugin_class):
    _REGISTRY[name] = plugin_class

def get(name: str):
    return _REGISTRY.get(name)
