# roblox-models

Every Roblox model we've made or picked, in one place, so any of our games can use them.

**[Browse the catalog →](CATALOG.md)** (previews of everything, with sizes and where each came from)

| Folder | What's in it |
|---|---|
| `blender/` | Our own models, written as code (trees, rocks, village buildings, swords, armor that fits any avatar, enemies, bedroom props, a dungeon kit, a port kit). Blender builds them. |
| `store/store.json` | Creator Store models we use, by asset id, with how to clean each one up. |
| `links/links.json` | Models of ours that are already on Roblox, by asset id (from any of our games). |
| `studio/<Game>/` | Models saved straight out of Studio as `.rbxm` / `.rbxmx` files. The first is [Build a Mob Farm](studio/Build%20a%20Mob%20Farm/README.md), with 458 models in 15 sets (pets, eggs, mobs, weapons, blocks, machines, village buildings, nature, props, effects). |
| `packs/<Game>/` | A game's own Blender models, copied whole with their scripts, `.blend` / `.fbx` files and setup code. The first is [Glaze Creations](packs/Glaze%20Creations/README.md), with 254 models (enemies, weapons, village, town and city buildings, decor). |
| `uploads/` | The Roblox mesh ids for the Blender models, one file per owner (see [Who can use what](#who-can-use-what)). |
| `luau/Art.luau` | The code a game uses to build Blender models (`Art.build`) and fit armor to a character (`Art.attach`). |
| `previews/` | Picture sheets of the Blender models, shown in the catalog. |
| `tools/` | Python tools: `art.py` (Blender), `store.py` (Creator Store picks), `catalog.py` (the catalog). |

## Adding models

After any of these, run `py -3.13 -I tools/catalog.py` to update the catalog, then commit and push.

**A model that's already on Roblox** (published from one of our games, or a package). Paste its link or id:

```powershell
py -3.13 -I tools/catalog.py link https://create.roblox.com/store/asset/1234567890 --name CrystalDrill --category Machines --from "Starite Depths" --owner "Glaze Creations Limited" --tags mining,drill
```

That one updates the catalog itself. To get a link for a model in Studio: right-click it → **Save to Roblox**, then copy the id from the Creator Hub.

**A model in a Studio place** (no need to publish it): right-click it in the Explorer → **Save to File...**, and save it as `studio/<Game name>/<ModelName>.rbxm`. To give it a category and notes, put a `<ModelName>.json` next to it:

```json
{ "category": "Machines", "tags": ["mining"], "notes": "Tier 3 drill with animated bit", "credit": "Idrees" }
```

A file can also hold a whole set (one Model with many inside, like `studio/Build a Mob Farm/Pets.rbxm`): add `"count"` to its json. A `<ModelName>.png` or `.jpg` next to the file is its picture in the catalog.

**A Creator Store model**: add an entry to `store/store.json` (copy one that's there). `front` is the direction the model faces when inserted, `scale` its default size, and `fixes` any clean-up touch-ups `tools/store.py` knows about.

**A Blender model**: write a function in one of the `blender/*.py` files that returns its pieces, add it to `MODELS` and to `CATEGORIES` in `blender/models.py`, then:

```powershell
py -3.13 -I tools/art.py build NewModel
py -3.13 -I tools/art.py preview
```

To get its meshes onto Roblox, see [Uploading Blender models](#uploading-blender-models).

Each piece says how it collides: `Box`, `Hull`, `Default`, `Precise` or `None`. Don't give big ground
meshes `Precise`: Roblox's convex decomposition of a large open sheet fills its valleys.

**Ground**: `blender/hub_terrain.py` is Bot in an RPG's harbour hub ground, a height field in world
coordinates cut into 256-stud chunks (`HubTerrain_<col>_<row>`, one catalog entry). Its meshes are only for
looking at; the game builds the ground you walk on from the same heights, which `write_heights` exports as
a Luau module (the file's docstring has the command).

**A game's own Blender models** (a game with its own Blender pipeline, like Glaze Creations): copy its scripts,
`.blend` / `.fbx` files and setup code into `packs/<Game>/`. Add a `models.json` listing the models (follow
`packs/Glaze Creations/models.json`) and a README saying how to use them. The catalog lists every model in it.

## Using it in a game

**1. Add it to the game** as a git submodule (once per game):

```powershell
git submodule add https://github.com/DankVibez/roblox-models.git lib/roblox-models
```

Anyone cloning that game afterwards uses `git clone --recursive`, or runs `git submodule update --init` in a clone they already have. To pull in models added since, run `git submodule update --remote lib/roblox-models` and commit.

**2. Give the game a `models.json`** in its root folder:

```json
{
 "owner": "glaze-creations-limited",
 "artData": "src/shared/ArtData.luau",
 "store": { "folder": "StoreArt", "slots": { "Portal": "StonePortal", "Shop": "MarketStall" } }
}
```

- `owner`: which `uploads/` file holds this game's mesh ids (whoever owns the game).
- `artData`: where to write the game's list of Blender models and their meshes.
- `store`: the Creator Store picks this game uses, and the names it knows them by.
- Optional `models`: a list of Blender model names, to include only those.

**3. Get the code into Studio.** `luau/Art.luau` has to sit in the same folder as the game's `ArtData`. With Rojo, map both into one folder in `default.project.json`:

```json
"Shared": {
  "$path": "src/shared",
  "Art": { "$path": "lib/roblox-models/luau/Art.luau" }
}
```

Then write the game's ArtData from the game's folder:

```powershell
py -3.13 -I lib/roblox-models/tools/art.py gen
```

A game with a lot of models gets its data in parts (`ArtData1.luau`, `ArtData2.luau`...) next to `ArtData.luau`, because Studio won't set a script longer than 200,000 characters. Commit them all.

**4. Use the models.**

```lua
local Art = require(ReplicatedStorage.Shared.Art)
Art.build("TreeRound2", CFrame.new(10, 0, 4), workspace)   -- a Blender model, pivot at its bottom centre
Art.attach("IronHelm_Head", character.Head, character)     -- armor, stretched to fit this character
```

For Creator Store picks, run `py -3.13 -I lib/roblox-models/tools/store.py` from the game's folder with Studio open in Edit mode. It inserts each pick cleaned up into `ServerStorage.<folder>` under the game's names, ready to clone. Linked models go in through the Toolbox (**Inventory** or the group's **Creations**) or `InsertService:LoadAsset(id)`. `.rbxm` files are dragged into Studio.

## Who can use what

Roblox only lets a game load meshes and models that belong to the game's owner (a person or a group), apart from models shared publicly on the Creator Store.

- **Same owner, nothing to do.** Everything uploaded for Glaze Creations Limited works in every game the group owns. Its mesh ids are in `uploads/glaze-creations-limited.json`. The files in `studio/Build a Mob Farm/` use meshes and images uploaded for the group too.
- **A game with a different owner** needs its own copy of the Blender meshes. Upload them from that game's Studio (below) with a new `owner` name in its `models.json`. That makes a new file in `uploads/`.
- **Linked models** work in games with the same owner. For anything else, open the model in that owner's Studio and re-publish it, or save it as a `.rbxm`.

## Uploading Blender models

1. `py -3.13 -I tools/art.py build` makes `export/AllArt.fbx`, with every model's pieces named `Model__Piece`.
2. In the game's Studio: **File → Import 3D**, pick `export/AllArt.fbx`, and import. The meshes upload to whoever owns the game.
3. From the game's folder, with the imported `AllArt` model still in Workspace:
   ```powershell
   py -3.13 -I lib/roblox-models/tools/art.py readback
   ```
   That reads the mesh ids off it, records them in `uploads/<owner>.json` and rewrites the game's ArtData.
4. Delete the imported model from Workspace, then commit and push this repo.

Roblox's importer turns meshes 180° around the vertical axis, and `Art.luau` turns them back.

## What you need

Windows, Python 3.13 (the `py` launcher), [Blender 5.2](https://www.blender.org/download/) in its default folder (for `art.py build` and `preview`), and Roblox Studio with its MCP server turned on (for `store.py` and uploads).
