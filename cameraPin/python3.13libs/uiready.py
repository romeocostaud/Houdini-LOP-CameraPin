# Pin the saved cameras again once the UI is ready, and whenever a scene is
# loaded. See cameraPin/python/camerapin/core.py.
try:
    from camerapin import core
    core.install_callback()
    core.restore()
except Exception:
    pass
