# Glaze Creations pack

Every Blender model from [Glaze Creations](https://github.com/DankVibez/Glaze-Creations), our co-op fantasy RPG,
copied whole from that game's own Blender pipeline. There are 254 models:

- 38 enemies: Floor 1 mobs, mini-bosses and bosses, rigged
- 3 NPCs
- 63 weapons
- 5 props
- 4 trees and bushes
- 109 buildings: village, town and city buildings and the King's Castle; the shops, smithies, inns, manors and castle
  have interiors
- 32 pieces of settlement decor: fences, lamps, stalls, carts, wells, statues and the city fountain

[CATALOG.md](../../CATALOG.md#glaze-creations) lists each one with its size and the preview sheets.

This is a copy. The source of truth is the Glaze Creations repo (copied from commit `a3879b8`, 2026-11-28). Make
changes there and copy them across again.

## What's here

| Path | What it is |
|---|---|
| `art/<Kind>/<Batch>.fbx` | Import this into Studio (**Home › Import 3D**). One file per batch. |
| `art/<Kind>/<Batch>.blend` | The Blender source. Each model is in its own collection. |
| `tools/blender/` | The scripts that build each batch (`build_*.py` and `glazelib.py`). Their README covers the conventions: scale, axes, rigs, budgets, buildings. |
| `src/server/Modules/AssetManifests/<Batch>.luau` | What every mesh is: colour, material, bone, colliders and named spots. The scripts write these. |
| `src/server/Modules/AssetSetup.luau` | A Studio command-bar tool that turns an imported batch into finished templates. |
| `src/client/Modules/CreatureAnimator.luau` | Procedural animation for the enemy and NPC rigs (idle, walk, attack, flinch, death), so no uploaded animations are needed. |
| `tools/studio/setup_foliage_templates.lua` | The command-bar script that sets up the trees and bushes. |
| `previews/<Batch>.png` | A line-up of each batch next to a red 5.5-stud player-sized pillar. |
| `models.json` | The model list the catalogue reads. |
| `../../studio/Glaze Creations/<Folder>.rbxm` | The finished templates saved out of Studio, one file per folder: `Enemies`, `Npcs`, `Weapons`, `Props`, `Foliage`, `Buildings`, `Decor`. |

## Using them in another game

**Games owned by Glaze Creations Limited (quickest).** Drag `studio/Glaze Creations/<Folder>.rbxm` from the repo root
into Studio. The meshes are already uploaded to the group, so the models work as they are. Put `Enemies`, `Npcs`,
`Weapons`, `Props` and `Foliage` in `ReplicatedStorage.Assets`, and `Buildings` and `Decor` in `ServerStorage.Assets`
(or wherever your game looks for them). You can also copy those folders straight out of the Glaze Creations place in
Studio and paste them into the other place.

**Any owner, or after changing a model.** Import the FBX, then let AssetSetup build the templates:

1. In Studio, go to **Home › Import 3D** and pick `art/<Kind>/<Batch>.fbx`. Set **Creator** to whoever owns the
   game, because the meshes upload to them. If the importer warns that an object is too large, set
   **File Geometry › Scale Factor** to 0.01.
2. Put `AssetSetup.luau` in `ServerScriptService.Server.Modules`, and the manifests in
   `ServerScriptService.Server.Modules.AssetManifests`, because AssetSetup looks for them there. With Rojo, map this
   pack's `src/server/Modules` folder there.
3. Run this in the command bar, on a line of its own:
   `require(game.ServerScriptService.Server.Modules.AssetSetup:Clone()).Run("<Batch>")`. If anything else in the
   same command errors, Studio undoes the whole command, import included.
4. The templates land in `ReplicatedStorage.Assets.Enemies`, `Npcs`, `Weapons` and `Props`, and in
   `ServerStorage.Assets.Buildings` and `Decor`. Don't run `AssetSetup.ApplyToMap()`: it swaps Glaze Creations'
   own map pieces.

For the trees, import `art/Foliage/Floor1Foliage.fbx` and run `tools/studio/setup_foliage_templates.lua` in the
command bar. They go to `ReplicatedStorage.Assets.Foliage`.

## What the templates look like

- **Enemies and NPCs:**
  - Each one has a `HumanoidRootPart` with its pivot at the feet, and a `Humanoid` with an `Animator`.
  - Every bone is an invisible part, joined by a `Motor6D` named after the bone. The visible meshes are welded to the
    bones inside a `Visual` folder.
  - Attributes: `Rig` and `Height`.
  - To animate one, call `CreatureAnimator.pose(state, now)` every frame. It returns `{ [boneName] = CFrame }`; write
    each CFrame into that joint's `Transform`. The game's `src/client/Controllers/EnemyAnimationController.luau` shows
    how it keeps the state up to date.
- **Weapons:**
  - Each one has an invisible `Handle` at the grip, with a `Grip` attachment. The blade runs along +Y.
  - Weld the Grip to the character's `RightGripAttachment`, or use the Handle in a Tool.
- **Props:** anchored, with the PrimaryPart `Base` and the pivot at the bottom.
- **Buildings and decor:**
  - The meshes are anchored and don't collide; invisible `Collider` parts do the collision.
  - The PrimaryPart `Pivot` sits at the centre of the footprint at ground level, with the front door facing −Z.
  - Named spots (a shopkeeper's place, a counter, a throne) are attachments on the Pivot.
  - Attributes include `Tier` (Village, Town, City...) and `Enterable` (it has an interior).
  - A lamp's pivot is its post. A fence segment's X axis is its length.
- **Foliage:** `Trunk` and `Leaves` MeshParts, with the pivot at the base of the trunk.

## Changing a model

The scripts find `art/` and the manifests relative to their own folder, so they work from inside this pack. You need
[Blender 5.2](https://www.blender.org/download/):

```powershell
& "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python tools/blender/build_weapons_a.py -- --preview previews/work
```

Then import the new FBX and run `AssetSetup.Run` again. Make the same change in the Glaze Creations repo too, or
make it there and copy it back here.
