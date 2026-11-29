# Build a Mob Farm

Every model from Build a Mob Farm, in 15 sets. Each file holds one Model with the set laid out side by side: drag the
file into Studio, then pull out the models you want.

| File | What's in it |
|---|---|
| `Pets.rbxm` | 56 pets from all 8 eggs, at the size they follow players in game |
| `Eggs.rbxm` | the 8 hatchery eggs and their pedestal |
| `Mobs.rbxm` | 114 mobs, 3 studs on their longest side |
| `Weapons.rbxm` | 20 weapons |
| `Blocks.rbxm` | 21 textured building blocks |
| `Machines.rbxm` | belts, damage blocks, the Collection Orb and a spawner cage |
| `Buildings.rbxm` | the village's buildings and landmarks |
| `Trees.rbxm`, `Nature.rbxm` | trees, bushes, rocks, crops, the waterfall |
| `Props.rbxm` | village, farm, beach and harbour props |
| `Villagers.rbxm` | 6 villager figures |
| `Island.rbxm` | the island's ground and paths (scenery only) |
| `Scenery.rbxm` | clouds and a small distant island |
| `LowPolyNature.rbxm` | the first low-poly kit, and the farm's entrance gate |
| `Effects.rbxm` | aura meshes and particle images |

The `.json` next to each file lists every model in it (`models`) with notes; the catalog shows a picture of each set.

- **Who can use them:** the meshes and textures are uploaded for Glaze Creations Limited, so they load in any game the
  group owns (see "Who can use what" in the main README).
- **How they were made:** each set was built in Studio by the game's own art code (PetKit, LowPoly, MapKit, WeaponKit,
  BlockKit, MachineArt), so the models look exactly as they do in game, and saved with Studio's SerializationService.
  The Blender sources live in the game's own project folder (`art/`), not in this repo.
- **Pivots:** every model stands on y = 0 with its pivot at its bottom centre, and everything is anchored.
- **Collision:** pets, mobs and effects don't collide. Map pieces collide through invisible `Collider` parts, the way
  the game does it.
