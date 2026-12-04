"""Every Blender model in the library, as code. Each function returns a list of lowpoly.Piece.

Nature lives in nature.py, weapons in weapons.py, armor in armor.py (Slime Meadow's higher tiers in armor_tiers.py), enemies in enemies.py and
bedroom props in bedroom.py, the dungeon kit in dungeon.py, the port kit in port.py, the townsfolk in npcs.py; the village buildings are here. MODELS is the registry (name ->
function), CATEGORIES (at the bottom) sorts them for the catalog.

Blender axes: +Y is the model's front (Roblox -Z), +Z is up. 1 unit = 1 stud. Props stand on
z = 0 around the origin. Weapons are built around the grip: the blade runs along +Y and its edge
along Z, so in the hand the edge (not the flat) leads the overhead chop.
"""

import math

from lowpoly import Piece, rng_for
from nature import bush, fence, flowers, grass_tuft, pebbles, rock, signpost, tree_pine, tree_round
from weapons import gloop_scepter, gloopcaliber, iron_sword, meadow_cleaver, wooden_sword
import armor
import armor_tiers
import enemies
import bedroom
import dungeon
import dungeon_crypt  # noqa: E402
import dungeon_hollow  # noqa: E402
import enemies_crypt  # noqa: E402
import enemies_hollow  # noqa: E402
import port
import hub_terrain
import weapons_new
import hub_harbour
import hub_nature
import hub_plaza
import hub_town
import intro_meadow
import intro_room
import back_gear
import npcs
import errand_props

# --------------------------------------------------------------------------------- hub


def lamp_post():
    post = Piece("Post", "Metal", (42, 42, 48), collide="Box")
    post.cyl(0.75, 0.6, 0.6, segments=8)
    post.cyl(0.22, 0.17, 8.2, at=(0, 0, 0.6), segments=6)
    post.cyl(0.5, 0.5, 0.22, at=(0, 0, 8.7), segments=8)
    for i in range(4):
        a = i / 4 * math.tau + math.pi / 4
        post.box((0.12, 0.12, 1.45), at=(math.cos(a) * 0.52, math.sin(a) * 0.52, 9.6))
    post.cyl(1.0, 0.12, 0.75, at=(0, 0, 10.3), segments=8)
    glow = Piece("Glow", "Neon", (255, 214, 150), collide="None", neon_light={"range": 22, "brightness": 1.2})
    glow.box((0.8, 0.8, 1.3), at=(0, 0, 9.6))
    return [post, glow]


def portal_arch():
    rng = rng_for("PortalArch")
    stone = Piece("Stone", "Slate", (124, 120, 132), collide="Default")
    dark = Piece("StoneDark", "Slate", (88, 84, 98), collide="Default")
    runes = Piece("Runes", "Neon", (176, 128, 255), collide="None")
    # stepped platform; the doorway's floor sits at z = 1
    dark.jitter(dark.box((23, 10.5, 0.55), at=(0, 0, 0.27)), 0.08, rng)
    stone.jitter(stone.box((19, 8.4, 0.5), at=(0, 0, 0.75)), 0.06, rng)
    for side in (-1, 1):
        x = side * 7.0
        dark.box((4.0, 4.0, 1.0), at=(x, 0, 1.5))  # plinth
        z = 2.0
        for height in (4.2, 3.8, 4.0, 3.6):
            v = stone.box((3.0, 3.0, height - 0.12), at=(x + rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), z + height / 2), rot=(0, 0, rng.uniform(-3, 3)))
            stone.jitter(v, 0.07, rng)
            z += height
        dark.box((3.8, 3.8, 0.9), at=(x, 0, z + 0.4))  # capital
        for rz in (4.0, 8.0, 12.0):
            runes.box((0.12, 0.7, 1.2), at=(x - side * 1.53, 0, rz))
    lintel_z = 18.6
    stone.jitter(stone.box((18.4, 3.4, 3.0), at=(0, 0, lintel_z)), 0.1, rng)
    dark.box((3.0, 3.8, 3.8), at=(0, 0, lintel_z + 0.4), taper=(0.75, 1.0))  # keystone
    runes.box((1.2, 0.15, 1.2), at=(0, 1.95, lintel_z + 0.3), rot=(0, 45, 0))
    return [stone, dark, runes]


def shop_stall():
    wood = Piece("Wood", "WoodPlanks", (138, 96, 58), collide="Box")
    posts = Piece("Posts", "Wood", (104, 72, 44), collide="None")
    red = Piece("Awning", "Fabric", (196, 60, 58), collide="None")
    cream = Piece("AwningStripe", "Fabric", (238, 226, 204), collide="None")
    goods = Piece("Crates", "WoodPlanks", (176, 136, 84), collide="None")
    sacks = Piece("Sacks", "Fabric", (196, 170, 120), collide="None")
    sign = Piece("Sign", "WoodPlanks", (86, 58, 34), collide="None")
    # counter: front faces +Y (customers)
    wood.box((14, 3.0, 3.0), at=(0, 0, 1.5))
    wood.box((14.6, 3.6, 0.35), at=(0, 0.1, 3.17))
    for x in (-6.8, 6.8):
        posts.box((0.7, 0.7, 10.6), at=(x, -2.4, 5.3))
        posts.box((0.7, 0.7, 8.6), at=(x, 2.0, 4.3))
    posts.box((14.4, 0.4, 0.4), at=(0, -2.4, 10.3))
    posts.box((14.4, 0.4, 0.4), at=(0, 2.0, 8.4))
    # striped awning sloping down to the front
    back = (-3.0, 10.9)
    front = (3.2, 8.5)
    length = math.dist(back, front)
    slope = math.degrees(math.atan2(back[1] - front[1], front[0] - back[0]))
    mid = ((back[0] + front[0]) / 2, (back[1] + front[1]) / 2)
    strips = 8
    for i in range(strips):
        x = -8 + 16 / strips * (i + 0.5)
        piece = red if i % 2 == 0 else cream
        piece.box((16 / strips, length, 0.22), at=(x, mid[0], mid[1]), rot=(-slope, 0, 0))
        # scalloped valance hanging off the front edge
        piece.loft([[(x - 1.0, front[0] + 0.05, front[1] - 0.05), (x + 1.0, front[0] + 0.05, front[1] - 0.05), (x, front[0] - 0.05, front[1] - 0.05)]], tip=(x, front[0] + 0.05, front[1] - 0.9))
    # goods
    goods.box((1.6, 1.4, 1.2), at=(-5.0, -0.2, 3.95), rot=(0, 0, 8))
    goods.box((1.2, 1.0, 0.9), at=(-3.4, 0.0, 3.8), rot=(0, 0, -6))
    goods.box((2.4, 2.4, 2.2), at=(8.4, 0.6, 1.1), rot=(0, 0, 12))
    goods.box((1.8, 1.8, 1.6), at=(8.6, 0.2, 3.0), rot=(0, 0, -10))
    sacks.ball(0.75, at=(4.4, 0.0, 3.95), squash=(1, 1, 1.15))
    sacks.ball(0.6, at=(5.5, 0.3, 3.85), squash=(1, 1, 1.1))
    sacks.ball(1.0, at=(-8.4, 1.0, 1.0), squash=(1, 1, 1.1))
    # hanging sign under the awning's front beam
    sign.box((6.0, 0.3, 1.8), at=(0, 2.0, 7.1))
    posts.box((0.12, 0.12, 0.5), at=(-2.2, 2.0, 8.1))
    posts.box((0.12, 0.12, 0.5), at=(2.2, 2.0, 8.1))
    return [wood, posts, red, cream, goods, sacks, sign]


def forge():
    rng = rng_for("Forge")
    stone = Piece("Stone", "Slate", (112, 104, 100), collide="Default")
    beams = Piece("Beams", "Wood", (92, 62, 40), collide="None")
    roof = Piece("Roof", "ClayRoofTiles", (150, 72, 52), collide="None")
    anvil = Piece("Anvil", "Metal", (64, 64, 72), collide="Box")
    embers = Piece("Embers", "Neon", (255, 118, 40), collide="None", neon_light={"range": 18, "brightness": 2})
    # three stone walls, open to the front (+Y)
    stone.jitter(stone.box((10, 0.9, 6.0), at=(0, -4.55, 3.0)), 0.06, rng)
    for x in (-4.55, 4.55):
        stone.jitter(stone.box((0.9, 10, 6.0), at=(x, 0, 3.0)), 0.06, rng)
    stone.box((10.6, 10.6, 0.4), at=(0, 0, 0.2))
    # hearth against the back wall, and the chimney rising out of the roof
    stone.box((4.0, 2.6, 2.2), at=(0, -2.9, 1.1))
    embers.box((3.0, 1.8, 0.25), at=(0, -2.8, 2.3))
    stone.jitter(stone.box((2.6, 2.6, 14.5), at=(-2.6, -3.2, 7.25), taper=(0.8, 0.8)), 0.05, rng)
    # roof beams and a gabled tile roof
    for x in (-4.6, 4.6):
        beams.box((0.6, 0.6, 6.2), at=(x, 4.6, 3.1))
    beams.box((10.8, 0.6, 0.6), at=(0, 4.6, 6.2))
    for side in (-1, 1):
        roof.box((6.6, 12.4, 0.45), at=(side * 2.9, 0, 7.6), rot=(0, side * 28, 0))
    # anvil out front on a stump
    beams.cyl(0.9, 0.85, 1.2, at=(0, 7, 0), segments=7)
    anvil.box((0.9, 1.6, 0.35), at=(0, 7, 1.35))
    anvil.box((0.5, 0.7, 0.4), at=(0, 7, 1.7))
    anvil.box((1.1, 2.4, 0.45), at=(0, 7.1, 2.1))
    anvil.loft([[(-0.45, 8.3, 1.9), (0.45, 8.3, 1.9), (0.45, 8.3, 2.32), (-0.45, 8.3, 2.32)]], tip=(0, 9.3, 2.25))
    return [stone, beams, roof, anvil, embers]


def appraiser():
    posts = Piece("Posts", "Wood", (110, 78, 50), collide="None")
    tent = Piece("Tent", "Fabric", (104, 72, 150), collide="None")
    trim = Piece("Trim", "Foil", (214, 172, 70), collide="None")
    rug = Piece("Rug", "Fabric", (160, 50, 56), collide="None")
    table = Piece("Table", "WoodPlanks", (120, 82, 52), collide="Box")
    orb = Piece("Orb", "Neon", (120, 220, 255), collide="None", neon_light={"range": 14, "brightness": 1.5})
    sides = 8
    radius = 5.2
    for i in range(sides):
        a = i / sides * math.tau + math.pi / sides
        posts.cyl(0.22, 0.2, 6.2, at=(math.cos(a) * radius, math.sin(a) * radius, 0), segments=5)
    tent.cyl(radius + 0.8, 0.25, 4.2, at=(0, 0, 6.0), rot=(0, 0, 360 / sides / 2), segments=sides)
    trim.cyl(radius + 0.95, radius + 0.95, 0.35, at=(0, 0, 5.85), rot=(0, 0, 360 / sides / 2), segments=sides)
    trim.cyl(0.12, 0.12, 1.4, at=(0, 0, 10.1), segments=5)
    trim.ball(0.35, at=(0, 0, 11.6))
    # back drapes between the rear posts, so it reads as a tent from the front
    for i in range(sides):
        a0 = i / sides * math.tau + math.pi / sides
        mid = a0 + math.pi / sides
        if math.sin(mid) < -0.3:
            tent.box((2 * radius * math.sin(math.pi / sides), 0.15, 5.4), at=(math.cos(mid) * radius * 0.93, math.sin(mid) * radius * 0.93, 3.0), rot=(0, 0, math.degrees(mid) + 90))
    rug.cyl(4.2, 4.2, 0.08, segments=sides)
    table.cyl(1.3, 1.3, 0.25, at=(0, -1.2, 2.6), segments=8)
    table.cyl(0.25, 0.35, 2.6, at=(0, -1.2, 0), segments=6)
    trim.cyl(0.45, 0.3, 0.25, at=(0, -1.2, 2.85), segments=6)
    orb.ball(0.6, at=(0, -1.2, 3.65), subdiv=3)
    return [posts, tent, trim, rug, table, orb]


# --------------------------------------------------------------------------------- registry


def pipeline_test():
    box = Piece("Box", "Slate", (150, 150, 160))
    box.box((1, 2, 3), at=(0, 0, 1.5))
    cone = Piece("Cone", "Wood", (120, 80, 40), collide="None")
    cone.cyl(0.5, 0.0, 2, at=(3, 0, 0))
    return [box, cone]


MODELS = {
    "PipelineTest": pipeline_test,
    "TreeRound1": tree_round(1),
    "TreeRound2": tree_round(2),
    "TreeRound3": tree_round(3),
    "TreePine1": tree_pine(1),
    "TreePine2": tree_pine(2),
    "Rock1": rock(1),
    "Rock2": rock(2),
    "Rock3": rock(3),
    "Bush1": bush(1),
    "Bush2": bush(2),
    "GrassTuft": grass_tuft,
    "Flowers": flowers,
    "Pebbles": pebbles,
    "LampPost": lamp_post,
    "PortalArch": portal_arch,
    "ShopStall": shop_stall,
    "Forge": forge,
    "Appraiser": appraiser,
    "Fence": fence,
    "Signpost": signpost,
    "WoodenSword": wooden_sword,
    "IronSword": iron_sword,
    "MeadowCleaver": meadow_cleaver,
    "Gloopcaliber": gloopcaliber,
    "GloopScepter": gloop_scepter,
}

MODELS.update(armor.MODELS)
MODELS.update(armor_tiers.MODELS)
MODELS.update(enemies.MODELS)
MODELS.update(bedroom.MODELS)
MODELS.update(dungeon.MODELS)
MODELS.update(dungeon_hollow.MODELS)
MODELS.update(enemies_hollow.MODELS)
MODELS.update(dungeon_crypt.MODELS)
MODELS.update(enemies_crypt.MODELS)
MODELS.update(port.MODELS)
MODELS.update(hub_terrain.MODELS)
for kit in (hub_town, hub_plaza, hub_harbour, hub_nature, intro_meadow, intro_room, back_gear):
    MODELS.update(kit.MODELS)
MODELS.update(npcs.MODELS)
MODELS.update(errand_props.MODELS)
# (the five oldest weapons' remakes take over their names)
MODELS.update({name.removesuffix("New"): fn for name, fn in weapons_new.MODELS.items()})

# Where each model shows up in the catalog and the previews/ sheets. Armor sets are listed by
# themselves (their pieces carry a body-part bone), and so are the townsfolk's outfits, by the outfit's
# name (NpcSmith for NpcSmith_Head and so on). Add every new model to one of these.
CATEGORIES = {
    "Nature": ["TreeRound1", "TreeRound2", "TreeRound3", "TreePine1", "TreePine2", "Rock1", "Rock2", "Rock3", "Bush1", "Bush2", "GrassTuft", "Flowers", "Pebbles"],
    "Village": ["LampPost", "PortalArch", "ShopStall", "Forge", "Appraiser", "Fence", "Signpost"],
    "Weapons": ["WoodenSword", "IronSword", "MeadowCleaver", "Gloopcaliber", "GloopScepter", "MeadowSplitter", "Rootcutter", "Anchorfall", "MeadowguardSword", "SporewallSword", "ReefwardenSword", "GelTwins", "GloomTwins", "TidalTwins"],
    "Shields": ["MeadowguardShield", "SporewallShield", "ReefwardenShield"],
    "Enemies": ["Slime_Body", "KingSlime_Body", "BrambleSlime_Body", "GelsteelSlime_Body", "ShadeSlime_Body", "GoldenSlime_Body"],
    "Bedroom": ["GamingDesk", "BedroomWindow", "Phone"],
    "Dungeon": ["RuinWall1", "RuinWall2", "RuinPillar", "RuinPillarBroken", "GateArch", "GateDoor", "WallTorch", "TreasureChest", "TreasureChestLid", "ExitPortal", "FlagstonePath", "SpawnCircle"],
    "Port": ["PierSection", "Bollard", "CargoCrane", "NetRack", "SailingShip", "RowBoat", "Buoy", "Lighthouse", "Telescope"],
    "Hollow": ["HollowWall1", "HollowWall2", "HollowPillar", "HollowPillarBroken", "HollowArch", "HollowDoor", "HollowLamp", "HollowPath", "HollowSpawn", "HollowPortal", "HollowRock1", "HollowRock2", "HollowRock3", "HollowShrooms", "HollowFern", "HollowPuffball", "HollowSprouts", "HollowLog", "HollowRoots", "HollowToadstool1", "HollowToadstool2", "HollowGiant1", "HollowGiant2", "HollowVines", "HollowCrate", "HollowLantern", "HollowThrone", "HollowBanner"],
    "HollowEnemies": ["Sporeling_Body", "Puffcap_Body", "Mendcap_Body", "Gloomcap_Body", "GoldenTruffle_Body", "DonPortobello_Body", "DonsFedora_Head"],
    "Crypt": ["CryptWall1", "CryptWall2", "CryptPillar", "CryptPillarBroken", "CryptArch", "CryptDoor", "CryptSconce", "CryptPath", "CryptSpawn", "CryptPortal", "CryptRock1", "CryptRock2", "CryptRock3", "CryptKelp", "CryptCoral1", "CryptCoral2", "CryptBones", "CryptUrn", "CryptShells", "CryptChains", "CryptWeeds", "CryptBanner", "CryptCandles", "CryptCandelabra", "CryptTombstone1", "CryptTombstone2", "CryptTreasure", "CryptSarcophagus", "CryptStatue", "CryptAnchor", "CryptTower", "CryptMast", "CryptWreck"],
    "CryptEnemies": ["DrownedBones_Body", "BarnacleCrab_Body", "Tidecaller_Body", "DrownedWisp_Body", "GildedMimic_Body", "AdmiralBarnacle_Body", "AdmiralTricorne_Head"],
    "Town": ["HubShop", "HubForge", "HubAppraiser", "HubHouseBaker", "HubHouseCobbler", "HubHouseFlorist", "HubWarehouse", "HubPortal"],
    "Plaza": ["PlazaCentre", "PlazaQuarter", "PlazaRoadQuarter", "PlazaWalkQuarter", "PlazaOverlook", "PlazaBedA", "PlazaBedB", "PlazaBalustrade", "PlazaPier", "PlazaLamp", "PlazaLampSmall", "PlazaBench", "PlazaSignpost", "PlazaBannerPole", "PlazaNoticeBoard", "PlazaStallFish", "PlazaStallFruit", "PlazaStallPotion", "PlazaBarrels", "PlazaCrates", "PlazaSacks", "PlazaHandCart", "PlazaHayCart", "PlazaHedge", "PlazaPlanter", "PlazaTelescope", "PlazaPennant", "PlazaLaundry1", "PlazaLaundry2", "PlazaLaundry3", "PlazaWell", "PlazaYard", "PlazaDummySlime", "PlazaDummyMushroom", "PlazaDummyPirate"],
    "Harbour": ["HarbourSteps", "HarbourTerraceWest", "HarbourTerraceEast", "HarbourQuayWest", "HarbourQuayEast", "HarbourQuayMid", "HarbourBreakwater", "HarbourLighthouse", "HarbourPier", "HarbourPierEnd", "HarbourShip", "HarbourSloop", "HarbourRowBoat", "HarbourBuoy", "HarbourBollard", "HarbourCrane", "HarbourNetRack", "HarbourLobsterPots", "HarbourFishCrates", "HarbourRopeCoil", "HarbourAnchor", "HarbourLamp", "HarbourCargo", "HarbourFishTable", "HarbourSign"],
    "Wild": ["WildOak1", "WildOak2", "WildOak3", "WildPine1", "WildPine2", "WildBirch1", "WildBirch2", "WildBlossom1", "WildBlossom2", "WildWillow1", "WildShrub1", "WildShrub2", "WildShrub3", "WildWildflowers1", "WildWildflowers2", "WildWildflowers3", "WildWildflowers4", "WildGrass1", "WildGrass2", "WildGrass3", "WildFern", "WildReeds", "WildMushrooms", "WildPebbles", "WildBoulder1", "WildBoulder2", "WildBoulder3", "WildLog", "WildStump", "WildIvy", "WildForest1", "WildForest2", "WildForest3", "WildOutcrop1", "WildOutcrop2", "WildOutcrop3", "WildWindmill", "WildWindmillBase", "WildFarm", "WildRuin", "WildTower"],
    "Tutorial": ["TutorialGround", "TutorialFence", "TutorialPost", "TutorialGate", "TutorialSign", "TutorialRack", "TutorialTarget", "TutorialHay", "TutorialCart", "TutorialCampfire", "TutorialTent", "TutorialBanner", "TutorialScarecrow", "TutorialPond", "TutorialBeehive", "TutorialWell", "TutorialHill1", "TutorialHill2", "TutorialCloud1", "TutorialCloud2"],
    "BedroomNight": ["RoomShell", "RoomWindow", "RoomDoor", "RoomBed", "RoomNightstands", "RoomDesk", "RoomChair", "RoomRug", "RoomDresser", "RoomChairReading", "RoomMirror", "RoomChest", "RoomShelves", "RoomPlants", "RoomLaundry", "RoomWallArt", "RoomFairyLights", "RoomCeilingLamp", "RoomClutter", "RoomPhone", "RoomGarden", "RoomHouseA", "RoomHouseB", "RoomStreetLamp", "RoomMoon", "RoomCloudNight"],
    "BackGear": ["BackScabbardSword", "BackScabbardKatana", "BackScabbardRapier", "BackHook", "BackShieldStrap"],
    "NPCs": ["NpcMerchant", "NpcSmith", "NpcJeweller", "NpcGuard", "NpcSailor", "NpcDocker", "NpcFishwife", "NpcFarmer", "NpcBaker", "NpcLady", "NpcScholar", "NpcBard", "NpcPropHammer", "NpcPropBroom", "NpcPropMug", "NpcPropHalberd", "NpcPropLute", "NpcPropBasket", "NpcPropBook", "NpcPropGem", "NpcPropRollingPin", "NpcPropCoil", "NpcPropTelescope", "NpcPropFan"],
    "Errands": ["PropFishingRod", "PropBobber", "PropLoaf", "PropOre", "PropBuns", "PropRingBox", "PropCup", "PropFish", "PropParcel", "PropLetter"],
    "Hidden": ["PipelineTest"],
}
