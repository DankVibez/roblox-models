# Blender model scripts

Every model in the game is built by a Python script in this folder (AGENTS.md › Models), so models can be rebuilt,
reviewed in git and tweaked by changing numbers. The scripts share `glazelib.py`.

```
blender --background --factory-startup --python tools/blender/<script>.py -- --preview <folder>
```

`--preview <folder>` also renders `<Model>_front.png`, `<Model>_back.png` and `_lineup.png` (every model next to a
red 5.5-stud player-sized pillar). `--only A,B` builds just those models while you iterate (don't commit a partial
batch: run the whole script before committing).

A script builds one **batch** and calls `G.save_batch(batch, models, "<Kind folder>")`, which writes:

| File | What it is |
| --- | --- |
| `art/<Kind>/<Batch>.blend` | The source. Open it in Blender to look around (one collection per model; empties mark bone pivots). |
| `art/<Kind>/<Batch>.fbx` | What you import into Studio (Home › Import 3D). |
| `src/server/Modules/AssetManifests/<Batch>.luau` | What every mesh is: model, colour, Roblox material, bone, joints. Generated; don't edit. |

Then in Studio, after importing the FBX, run in the command bar:

```lua
require(game.ServerScriptService.Server.Modules.AssetSetup:Clone()).Run("<Batch>")
```

`AssetSetup` turns the imported meshes into templates in `ReplicatedStorage.Assets.<Enemies|Weapons|Props|Npcs>`:
rigged enemies (HumanoidRootPart, Humanoid, Motor6D joints), weapons (Handle + Grip), props. See
docs/ARCHITECTURE.md §9. Then `require(game.ServerScriptService.Server.Modules.AssetSetup:Clone()).ApplyToMap()` swaps
the waystones, Floor gate, NPCs and training dummies already in Workspace for the new models.

Tips from the first imports (2026-11-25):
- In the importer, keep **Creator** set to the group (Glaze Creations Limited); uploads go to it.
- The FBX comes in 100× too big (Blender writes centimetres). AssetSetup copes with any scale, but if the importer
  warns that an object is too large, set **File Geometry › Scale Factor** to 0.01.
- Run `AssetSetup.Run` on its own line in the command bar. If anything after it in the same command errors, Studio
  undoes the whole command, which deletes the import too, and you have to import again.

## Conventions

- **1 Blender unit = 1 stud.** A player is about 5.5 studs tall.
- **Models stand on z = 0 and face +Y.** Their right is +X. (In Roblox: facing −Z, up +Y.)
- **One Part = one MeshPart:** one colour, one Roblox material. Split a mesh by colour (skin, cloth, metal...) and by
  bone (a mesh can only move with one bone).
- **Weapons:** the grip (where the hand closes) is at the origin, the blade or head points up +Z, the edge (width) runs
  along X, the flat (thickness) along Y. Sizes: dagger ~2, mace ~3.5, one-handed sword ~4.5, katana and rapier ~4.6,
  greatsword ~6.5, staff ~6.5 (grip a third of the way up, so the shaft runs from about −2 to +4.5).
- **Rigs** (`G.RIGS`): enemies and NPCs pick a rig and place bone pivots with `model.bone(name, pivot)`. The root bone
  (first in the list) is required, the rest are optional. Model in a relaxed rest pose: limbs hanging straight down,
  weapons held in the right hand pointing forward and a little up (attach them to `RightForearm`, or `RightArm` with no
  forearm). Pivots go where the joint bends: shoulders, elbows, hips, knees, the base of the neck, the root of a tail or
  wing. The client animates these bones (`src/client/Modules/CreatureAnimator.luau`).
- **`hip`** is how high the HumanoidRootPart floats above the ground (Humanoid.HipHeight): the hip pivot height for
  bipeds, the shoulder/hip height of the legs for quadrupeds, a little (0.2–0.4) for slimes and posts, and the hover
  height under the body for floaters.
- **Colour variants** that only change colours (slime colours, elemental golems) use `model.recolor(...)`: Studio makes
  them from the same meshes, so nothing extra is uploaded.
- **Budgets** (triangles): fodder 4–8k, uncommon/rare 6–12k, mini-boss 12–20k, boss 18–30k, building 3–20k (landmarks up to 60k), weapon 0.5–3k (legendary up
  to 5k), prop 2–10k. Keep each mesh under 10k and each model under about 45 meshes.

## Buildings and decor (T-123..T-125)

- Kind `"Building"` (houses, shops, castles) or `"Decor"` (fences, wells, stalls, lamps, carts). Their templates go to
  `ServerStorage.Assets.Buildings` / `Decor`, because they're only copied onto the map in Studio.
- **Origin = the centre of the footprint at ground level; the front (main door) faces +Y.** Layout scripts rely on
  this. Give every building a foundation that reaches about 2 studs below z = 0, so it sits well on uneven ground.
- **Scale:** a player is 5.5 studs tall. Doors are about 4.5 wide × 8 tall, a storey is about 11–12 studs, a small
  cottage is about 20 × 16 studs.
- **Collision is boxes, not meshes:** the meshes never collide. Add `model.collider(size, at, r=..., shape="Box" or
  "Wedge")` blocks for walls, floors, stairs, roofs (wedges), counters and big furniture. Studio turns them into
  invisible Parts, which costs no uploads. Leave doorways open on buildings players can enter; houses they can't enter
  just need one box for the body and wedges or a box for the roof.
- **Walls are solid** (boxes or thick shapes, never single planes): Roblox only draws the front of each face.
- **Houses you can't enter:** shut doors, and windows that hide the empty inside (dark glass, curtains or shutters).
  **Buildings you can enter** (shops, smithies, the enchanter, mansions, the castle) get a full interior: floor,
  furniture, counters, shelves, lights (`glow=`), rugs, decorations.
- Keep a building to about 25 meshes (landmarks with interiors up to about 60), each mesh under 10k triangles. Merge
  everything of one colour and material into one Part, even if it's spread across the building.
- Budget traps: `Part.box(bevel=...)` defaults to `segments=2` (about 100 triangles a box), so pass `segments=1` on
  buildings. Each Part welds touching vertices when it's finished, so boxes stacked flush in one Part can end up sharing
  edges; offset them a hair if that matters.
- Decor templates are placed by their pivot: a lamp's pivot is its post (the arm reaches out over the street in
  front), a fence segment's X is its length (SettlementBuilder lines them up end to end).

## Style

A stylised, chunky fantasy look with an anime edge, matching the dark chunky UI (T-127):

- **Readable silhouettes first.** Exaggerate what makes the creature itself: big heads and eyes on low-level critters,
  heavy shoulders and fists on brutes, long limbs on trolls, huge horns and weapons on bosses.
- **Smooth, rounded organic shapes** (`subdiv=1` on skin, fur and blobs) and **crisp hard-surface shapes** (bevels and
  `sharp=30..40` on metal, wood and stone). Avoid plain unbevelled boxes.
- **2–4 main colours plus one accent** from `G.PALETTE` (or close to it), with darker/lighter shades (`G.shade`) for
  depth: a darker belly or back, lighter tips.
- **Neon** for eyes, runes, crystals, magic cores and legendary glows, used sparingly so it pops. Parts with `glow=`
  also get a PointLight.
- **Detail grows with rank:** fodder gets clean shapes and a couple of fun details (teeth, a patch, a strap); rare mobs
  get armour plates, scars, markings and trinkets; mini-bosses and bosses get layered armour, crowns, capes, chains,
  glowing runes, big signature weapons and asymmetry.
- Weapons get more intricate with rarity: Common = plain, practical; Uncommon = themed (fangs, bone, fur wraps);
  Rare = gems and fine metal; Epic = elemental glow and ornate guards; Legendary = unique silhouettes, gold, glowing
  cores.
