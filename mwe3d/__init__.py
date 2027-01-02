"""mwe3d: a compact 3D engine for My Winter Editor and its plugins.

Pure Python on PyQt5's OpenGL classes (plus a few raw GL calls through ctypes): no numpy,
no moderngl, no PyOpenGL. OpenGL 3.3 core.

    from mwe3d import Scene, View, render_image
    from mwe3d.corris import CorrisModel
"""
from .renderer import Camera, Marker, Material, MeshData, Obj, Renderer, Scene  # noqa: F401
from .view import View, render_image  # noqa: F401

__version__ = "0.1"
