"""Island definitions: which Italy backdrop meshes become playable terrain, and where their TerrainBlocks go.

Backdrop indices are line numbers (0-based) of main/MissionGroup/static_stuff/backdrops/items.level.json.
Terrain blocks are 4096x4096; `sq` is the squareSize (metres per heightmap cell); `origin` the block's
south-west corner (TerrainBlock position). Rows of the .ter heightmap run south->north (row = y).
"""
SEA = 137.6          # Ocean1 WaterPlane z
TER_Z0 = 100.0       # TerrainBlock position z
TER_MAXH = 500.0     # TerrainBlock maxHeight
N = 4096

ISLANDS = [
    # one 2048 TerrainBlock per island (render); physics comes from collision meshes (see collision.py)
    dict(key='east', name='Isola di Levante', backdrop=0, origin=(4520.0, -936.0), sq=2.0, tiles=(1, 1), seed=11),
    dict(key='southeast', name='Isola del Sole', backdrop=6, origin=(1650.0, -7373.0), sq=2.6, tiles=(1, 1), seed=23),
    dict(key='southwest', name='Isola dei Venti', backdrop=5, origin=(-7864.0, -6062.0), sq=2.5, tiles=(1, 1), seed=37),
]
