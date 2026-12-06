bl_info = {
    "name": "Ludo3D DLC Tools",
    "author": "nufat",
    "version": (0, 9, 0),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar (N) > Ludo3D",
    "description": "Katalog Pion & Map 1:1 (BlenderKit), Save As remix, Auto-Thumbnail PNG, 1-klik publish DLC & MCP",
    "category": "Import-Export",
}

import bpy

from . import mcp_server, preferences, previews, properties
from .operators import dice as op_dice
from .operators import dlc as op_dlc
from .operators import library as op_library
from .operators import map as op_map
from .operators import mcp as op_mcp
from .operators import pawn as op_pawn
from .operators import project as op_project
from .operators import studio_sync as op_studio_sync
from .panels import main as panels_main

# Urutan penting: PropertyGroup & Preferences dulu, panel induk sebelum sub-panel.
_CLASSES = (
    preferences.LUDO3D_AP_Preferences,
    properties.LUDO3D_PG_CatalogItem,
    properties.LUDO3D_PG_Settings,
    op_project.LUDO3D_OT_check_project,
    *op_library.CLASSES,
    *op_pawn.CLASSES,
    *op_map.CLASSES,
    *op_dice.CLASSES,
    *op_dlc.CLASSES,
    *op_mcp.CLASSES,
    *op_studio_sync.CLASSES,
    panels_main.LUDO3D_UL_catalog_item,
    panels_main.LUDO3D_PT_main,
    panels_main.LUDO3D_PT_studio_sync,
    panels_main.LUDO3D_PT_library,
    panels_main.LUDO3D_PT_mcp,
    panels_main.LUDO3D_PT_pawn,
    panels_main.LUDO3D_PT_map,
    panels_main.LUDO3D_PT_dice,
    panels_main.LUDO3D_PT_dlc,
    panels_main.LUDO3D_PT_project,
)


def register():
    for cls in _CLASSES:
        bpy.utils.register_class(cls)
    previews.register()
    bpy.types.Scene.ludo3d = bpy.props.PointerProperty(type=properties.LUDO3D_PG_Settings)
    bpy.types.Scene.ludo3d_pawns = bpy.props.CollectionProperty(type=properties.LUDO3D_PG_CatalogItem)
    bpy.types.Scene.ludo3d_boards = bpy.props.CollectionProperty(type=properties.LUDO3D_PG_CatalogItem)
    bpy.types.Scene.ludo3d_studio_pawns = bpy.props.CollectionProperty(type=properties.LUDO3D_PG_CatalogItem)
    bpy.types.Scene.ludo3d_studio_maps = bpy.props.CollectionProperty(type=properties.LUDO3D_PG_CatalogItem)
    bpy.types.Scene.ludo3d_studio_dice = bpy.props.CollectionProperty(type=properties.LUDO3D_PG_CatalogItem)
    bpy.types.Scene.ludo3d_studio_prefabs = bpy.props.CollectionProperty(type=properties.LUDO3D_PG_CatalogItem)


def unregister():
    mcp_server.RUNTIME.stop()
    previews.unregister()
    del bpy.types.Scene.ludo3d_studio_prefabs
    del bpy.types.Scene.ludo3d_studio_dice
    del bpy.types.Scene.ludo3d_studio_maps
    del bpy.types.Scene.ludo3d_studio_pawns
    del bpy.types.Scene.ludo3d_boards
    del bpy.types.Scene.ludo3d_pawns
    del bpy.types.Scene.ludo3d
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
