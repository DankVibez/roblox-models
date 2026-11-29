--!strict
-- Procedural animation for creature rigs (T-131). Models built by AssetSetup from Blender meshes have one Motor6D per
-- bone, named after the bone (tools/blender/glazelib.py RIGS). Every frame EnemyAnimationController asks this module
-- for a pose and writes it into the joints' Transform, so creatures walk, breathe, attack, flinch and fall over without
-- any uploaded animations.
--
-- Axes: a joint's Transform rotates its bone about the pivot in the model's own axes at rest: X = right, Y = up,
-- Z = back. A positive X rotation swings a hanging limb forward (and tips a forward-pointing head or jaw up).
--
--   local pose = CreatureAnimator.pose(state, now)   -- { [boneName] = CFrame }

local CreatureAnimator = {}

-- Everything the animator needs to know about one creature (EnemyAnimationController keeps these up to date).
export type State = {
	rig: string,
	height: number,
	-- Horizontal speed (studs/s, smoothed) and how far through the gait cycle it is (radians).
	speed: number,
	phase: number,
	seed: number,
	-- The attack being telegraphed: when it started, its wind-up and its telegraph shape.
	attackStart: number?,
	attackWindup: number,
	attackShape: string?,
	hitAt: number,
	deadAt: number?,
}

export type Pose = { [string]: CFrame }

local STRIKE_SECONDS = 0.22
local RECOVER_SECONDS = 0.35
local DEATH_SECONDS = 0.6
local FLINCH_SECONDS = 0.3

local sin, cos, abs, clamp, exp = math.sin, math.cos, math.abs, math.clamp, math.exp
local IDENTITY = CFrame.identity

local function rx(a: number): CFrame
	return CFrame.Angles(a, 0, 0)
end

local function ease(t: number): number
	t = clamp(t, 0, 1)
	return t * t * (3 - 2 * t)
end

-- How far into an attack: windup (0..1 while winding up), strike (0..1 just after), weight (fades in and out).
local function attackProgress(state: State, now: number): (number, number, number)
	local start = state.attackStart
	if not start then
		return 0, 0, 0
	end
	local t = now - start
	local windup = math.max(state.attackWindup, 0.05)
	if t < windup then
		return ease(t / windup), 0, ease(t / 0.15)
	end
	local after = t - windup
	if after < STRIKE_SECONDS then
		return 1, ease(after / STRIKE_SECONDS), 1
	end
	local recover = (after - STRIKE_SECONDS) / RECOVER_SECONDS
	return 1, 1, 1 - ease(recover)
end

local function flinch(state: State, now: number): number
	local t = now - state.hitAt
	if t < 0 or t > FLINCH_SECONDS then
		return 0
	end
	return exp(-t * 10) * sin(t * 30) * 0.6 + (1 - t / FLINCH_SECONDS) * 0.4
end

-- Blends `over` into `base` by weight w (bones missing from `over` keep the base pose).
local function blend(base: Pose, over: Pose, w: number): Pose
	if w <= 0 then
		return base
	end
	for bone, cf in over do
		base[bone] = (base[bone] or IDENTITY):Lerp(cf, w)
	end
	return base
end

-- Rigs -----------------------------------------------------------------------------------------------------------

local function biped(state: State, now: number): Pose
	local move = clamp(state.speed / (state.height * 2.2), 0, 1.4)
	local p, h = state.phase, state.height
	local t = now + state.seed
	local legSwing = 0.55 * move
	local breathe = sin(t * 1.7) * 0.035
	local pose: Pose = {
		Hips = CFrame.new(0, -abs(sin(p)) * 0.05 * h * move + breathe * 0.1, 0)
			* CFrame.Angles(0, sin(p) * 0.1 * move, 0),
		Torso = CFrame.Angles(breathe - 0.08 * move, -sin(p) * 0.12 * move, 0),
		Head = CFrame.Angles(-breathe * 0.6, sin(t * 0.45) * 0.25 * (1 - move), 0),
		LeftLeg = rx(sin(p) * legSwing),
		RightLeg = rx(-sin(p) * legSwing),
		LeftShin = rx(-(0.5 + 0.5 * sin(p + math.pi / 2)) * legSwing * 1.1),
		RightShin = rx(-(0.5 - 0.5 * sin(p + math.pi / 2)) * legSwing * 1.1),
		LeftArm = CFrame.Angles(-sin(p) * 0.5 * move, 0, -0.06 - breathe),
		RightArm = CFrame.Angles(sin(p) * 0.5 * move, 0, 0.06 + breathe),
		LeftForearm = rx(0.15 + 0.25 * move),
		RightForearm = rx(0.15 + 0.25 * move),
		Tail = CFrame.Angles(0, sin(t * 2.2) * 0.35, 0),
		LeftWing = CFrame.Angles(0, -0.15 + sin(t * 5) * 0.12, 0),
		RightWing = CFrame.Angles(0, 0.15 - sin(t * 5) * 0.12, 0),
		Cape = rx(0.08 + 0.3 * move + sin(t * 2.4) * 0.04),
		Jaw = IDENTITY,
	}

	local windup, strike, w = attackProgress(state, now)
	if w > 0 then
		local shape = state.attackShape
		local over: Pose
		if shape == "Projectile" then
			-- Point the right arm (or both, for casters) at the target, then push.
			local arm = 1.2 + 0.35 * windup - 0.25 * strike
			over = {
				Torso = CFrame.Angles(-0.05, 0.25 * windup - 0.35 * strike, 0),
				RightArm = CFrame.Angles(arm, 0, 0.1),
				RightForearm = rx(0.2 - 0.2 * strike),
				LeftArm = CFrame.Angles(0.4 * windup, 0, -0.2),
				Head = rx(0.05),
			}
		elseif shape == "Sphere" or shape == "Summon" then
			-- Both arms up, then a slam (or a raised call for summons).
			local up = 2.7 * windup - (if shape == "Summon" then 0 else 2.4 * strike)
			over = {
				Hips = CFrame.new(0, (0.05 * windup - 0.12 * strike) * h, 0),
				Torso = rx(0.25 * windup - 0.55 * strike),
				LeftArm = CFrame.Angles(up, 0, -0.25),
				RightArm = CFrame.Angles(up, 0, 0.25),
				LeftForearm = rx(0.3),
				RightForearm = rx(0.3),
				Head = rx(0.2 * windup - 0.2 * strike),
				Jaw = rx(-0.35 * windup),
			}
		elseif shape == "Line" then
			-- Crouch and draw back, then lunge forward.
			over = {
				Hips = CFrame.new(0, -0.08 * h * windup, 0),
				Torso = rx(0.15 * windup - 0.5 * strike),
				LeftLeg = rx(0.4 * windup - 0.2 * strike),
				RightLeg = rx(-0.5 * windup + 0.6 * strike),
				LeftShin = rx(-0.6 * windup),
				RightShin = rx(-0.3 * windup),
				RightArm = CFrame.Angles(-0.6 * windup + 2.0 * strike, 0, 0.2),
				LeftArm = CFrame.Angles(-0.4 * windup + 0.8 * strike, 0, -0.2),
			}
		else
			-- Cone: a big swing from over the shoulder across the body.
			over = {
				Torso = CFrame.Angles(0.1 * windup - 0.35 * strike, -0.45 * windup + 0.8 * strike, 0),
				RightArm = CFrame.Angles(2.5 * windup - 1.6 * strike, 0, 0.35 * windup - 0.5 * strike),
				RightForearm = rx(0.5 * windup),
				LeftArm = CFrame.Angles(0.3 * windup, 0, -0.3),
				Jaw = rx(-0.3 * windup),
			}
		end
		blend(pose, over, w)
	end
	local f = flinch(state, now)
	if f ~= 0 then
		pose.Torso = (pose.Torso :: CFrame) * rx(-0.35 * f)
		pose.Head = (pose.Head :: CFrame) * rx(-0.3 * f)
	end
	return pose
end

local function quadruped(state: State, now: number): Pose
	local move = clamp(state.speed / (state.height * 2.4), 0, 1.6)
	local p, h = state.phase, state.height
	local t = now + state.seed
	local gallop = clamp((move - 0.9) / 0.4, 0, 1)
	-- Trot: diagonal pairs together. Gallop: front pair and back pair together, a beat apart.
	local fl = sin(p)
	local fr = sin(p + math.pi * (1 - gallop * 0.85))
	local bl = sin(p + math.pi * (1 - gallop * 0.4))
	local br = sin(p + gallop * 0.6)
	local swing = 0.5 * math.min(move, 1.2)
	local breathe = sin(t * 1.6) * 0.03
	local pose: Pose = {
		Body = CFrame.new(0, -abs(sin(p)) * 0.04 * h * move + breathe * 0.08 * h, 0)
			* rx(sin(p * 2) * 0.04 * move + gallop * sin(p) * 0.08),
		Head = CFrame.Angles(-breathe * 0.8 - sin(p * 2) * 0.05 * move, sin(t * 0.4) * 0.3 * (1 - move), 0),
		Jaw = rx(-0.04 - 0.04 * sin(t * 1.6)),
		FrontLeftLeg = rx(fl * swing),
		FrontRightLeg = rx(fr * swing),
		BackLeftLeg = rx(bl * swing),
		BackRightLeg = rx(br * swing),
		FrontLeftLower = rx(-math.max(0, -cos(p)) * swing * 1.2),
		FrontRightLower = rx(-math.max(0, -cos(p + math.pi)) * swing * 1.2),
		BackLeftLower = rx(math.max(0, cos(p + math.pi)) * swing * 1.0),
		BackRightLower = rx(math.max(0, cos(p)) * swing * 1.0),
		Tail = CFrame.Angles(0.15 * move, sin(t * 2.4) * 0.35 + sin(p) * 0.15 * move, 0),
		Tail2 = CFrame.Angles(0, sin(t * 2.4 - 0.8) * 0.3, 0),
		LeftWing = CFrame.Angles(0, 0, -(0.05 + sin(t * 4) * 0.06 + move * 0.25 * (0.5 + 0.5 * sin(t * 8)))),
		RightWing = CFrame.Angles(0, 0, 0.05 + sin(t * 4) * 0.06 + move * 0.25 * (0.5 + 0.5 * sin(t * 8))),
	}

	local windup, strike, w = attackProgress(state, now)
	if w > 0 then
		local shape = state.attackShape
		local over: Pose
		if shape == "Sphere" or shape == "Summon" then
			-- Rear up on the hind legs and slam down (wings spread for gale attacks).
			local rear = 0.55 * windup - 0.7 * strike
			over = {
				Body = CFrame.new(0, (0.18 * windup - 0.2 * strike) * h, 0.1 * h * windup) * rx(rear),
				FrontLeftLeg = rx(0.9 * windup - 0.9 * strike),
				FrontRightLeg = rx(0.7 * windup - 0.9 * strike),
				BackLeftLeg = rx(-0.4 * windup),
				BackRightLeg = rx(-0.4 * windup),
				Head = rx(0.3 * windup - 0.3 * strike),
				Jaw = rx(-0.6 * windup),
				LeftWing = CFrame.Angles(0, 0, -1.1 * windup + 0.8 * strike),
				RightWing = CFrame.Angles(0, 0, 1.1 * windup - 0.8 * strike),
			}
		elseif shape == "Line" then
			-- Crouch low, then leap forward with the legs stretched out.
			over = {
				Body = CFrame.new(0, (-0.1 * windup + 0.15 * strike) * h, -0.1 * h * strike)
					* rx(0.1 * windup - 0.25 * strike),
				FrontLeftLeg = rx(-0.3 * windup + 1.0 * strike),
				FrontRightLeg = rx(-0.3 * windup + 1.0 * strike),
				BackLeftLeg = rx(0.4 * windup - 0.9 * strike),
				BackRightLeg = rx(0.4 * windup - 0.9 * strike),
				Head = rx(-0.2 * windup + 0.15 * strike),
				Jaw = rx(-0.7 * windup),
				LeftWing = CFrame.Angles(0, 0, -0.8 * strike),
				RightWing = CFrame.Angles(0, 0, 0.8 * strike),
			}
		elseif shape == "Projectile" then
			-- Head up, jaws wide, then thrust forward (a roar, a spit, a feather volley).
			over = {
				Body = rx(0.12 * windup - 0.12 * strike),
				Head = rx(0.45 * windup - 0.6 * strike),
				Jaw = rx(-0.8 * windup + 0.4 * strike),
				LeftWing = CFrame.Angles(0, 0, -0.9 * windup),
				RightWing = CFrame.Angles(0, 0, 0.9 * windup),
			}
		else
			-- Cone: rear the head back with the jaws open, then snap forward (bites and swipes).
			over = {
				Body = CFrame.new(0, 0, 0.05 * h * windup - 0.08 * h * strike) * rx(0.1 * windup - 0.12 * strike),
				Head = rx(0.35 * windup - 0.55 * strike),
				Jaw = rx(-0.9 * windup + 0.9 * strike),
				FrontLeftLeg = rx(0.6 * windup - 0.4 * strike),
			}
		end
		blend(pose, over, w)
	end
	local f = flinch(state, now)
	if f ~= 0 then
		pose.Body = (pose.Body :: CFrame) * rx(0.12 * f)
		pose.Head = (pose.Head :: CFrame) * rx(0.35 * f)
	end
	return pose
end

local function slime(state: State, now: number): Pose
	local move = clamp(state.speed / (state.height * 2), 0, 1.3)
	local h = state.height
	local t = now + state.seed
	-- Hops while moving, wobbles while still.
	local hop = abs(sin(state.phase * 0.5)) * 0.32 * h * math.min(move, 1)
	local wobble = sin(t * 2.6) * 0.06
	local body = CFrame.new(0, hop + sin(t * 2.6) * 0.02 * h, 0) * CFrame.Angles(-0.18 * move, 0, wobble)
	local windup, strike, w = attackProgress(state, now)
	if w > 0 then
		-- Squat down, then spring up and land.
		local jump = (-0.12 * windup + 0.7 * sin(strike * math.pi)) * h
		body = body:Lerp(CFrame.new(0, jump, 0) * rx(0.15 * windup - 0.3 * strike), w)
	end
	local f = flinch(state, now)
	if f ~= 0 then
		body *= CFrame.Angles(0.25 * f, 0, 0.15 * f)
	end
	return { Body = body }
end

-- Shared by spiders and crabs: legs on both sides that step in two alternating groups.
local function walkerLegs(pose: Pose, legs: { string }, state: State, move: number, lift: number)
	for i, name in legs do
		local left = string.sub(name, -1) == "L"
		local group = if (i % 2 == 0) == left then 0 else math.pi
		local s = sin(state.phase + group)
		local side = if left then 1 else -1
		-- Swing forward and back (about Y) and lift the tip on the forward stroke (about Z).
		pose[name] =
			CFrame.Angles(0, s * 0.35 * move * side, -math.max(0, cos(state.phase + group)) * lift * side * move)
	end
end

local SPIDER_LEGS = { "Leg1L", "Leg2L", "Leg3L", "Leg4L", "Leg1R", "Leg2R", "Leg3R", "Leg4R" }
local CRAB_LEGS = { "Leg1L", "Leg2L", "Leg3L", "Leg1R", "Leg2R", "Leg3R" }

local function spider(state: State, now: number): Pose
	local move = clamp(state.speed / (state.height * 3), 0, 1.4)
	local t = now + state.seed
	local h = state.height
	local pose: Pose = {
		Body = CFrame.new(0, sin(state.phase * 2) * 0.03 * h * move + sin(t * 3) * 0.01 * h, 0),
		Abdomen = rx(sin(t * 1.8) * 0.05),
		Fangs = rx(sin(t * 5) * 0.08),
	}
	walkerLegs(pose, SPIDER_LEGS, state, math.max(move, 0.08), 0.35)
	local windup, strike, w = attackProgress(state, now)
	if w > 0 then
		if state.attackShape == "Projectile" then
			blend(pose, { Abdomen = rx(-0.6 * windup + 0.3 * strike), Body = rx(-0.1 * windup) }, w)
		else
			blend(pose, {
				Body = CFrame.new(0, 0.1 * h * windup - 0.1 * h * strike, -0.15 * h * strike)
					* rx(0.35 * windup - 0.5 * strike),
				Fangs = rx(-0.5 * windup + 0.5 * strike),
				Leg1L = CFrame.Angles(0.8 * windup, 0, 0),
				Leg1R = CFrame.Angles(0.8 * windup, 0, 0),
			}, w)
		end
	end
	local f = flinch(state, now)
	if f ~= 0 then
		pose.Body = (pose.Body :: CFrame) * rx(0.2 * f)
	end
	return pose
end

local function crab(state: State, now: number): Pose
	local move = clamp(state.speed / (state.height * 2.5), 0, 1.4)
	local t = now + state.seed
	local h = state.height
	local snap = math.max(0, sin(t * 1.3)) ^ 6
	local pose: Pose = {
		Body = CFrame.new(0, sin(state.phase * 2) * 0.03 * h * move, 0)
			* CFrame.Angles(0, 0, sin(state.phase) * 0.05 * move),
		LeftClaw = CFrame.Angles(0.1 + sin(t * 1.1) * 0.06, 0, 0),
		RightClaw = CFrame.Angles(0.1 + sin(t * 1.1 + 1) * 0.06, 0, 0),
		LeftPincer = rx(-0.35 * snap),
		RightPincer = rx(-0.35 * (math.max(0, sin(t * 1.3 + 2)) ^ 6)),
		Eyes = CFrame.Angles(sin(t * 2.1) * 0.1, sin(t * 1.4) * 0.2, 0),
	}
	walkerLegs(pose, CRAB_LEGS, state, math.max(move, 0.06), 0.3)
	local windup, strike, w = attackProgress(state, now)
	if w > 0 then
		local shape = state.attackShape
		if shape == "Projectile" then
			blend(pose, { Body = rx(0.2 * windup - 0.2 * strike) }, w)
		else
			local big = if shape == "Sphere" then 1.2 else 0.7
			blend(pose, {
				Body = rx(0.12 * windup - 0.15 * strike),
				LeftClaw = rx(big * windup - (big + 0.4) * strike),
				RightClaw = rx(big * windup - (big + 0.4) * strike),
				LeftPincer = rx(-0.6 * windup + 0.6 * strike),
				RightPincer = rx(-0.6 * windup + 0.6 * strike),
			}, w)
		end
	end
	local f = flinch(state, now)
	if f ~= 0 then
		pose.Body = (pose.Body :: CFrame) * rx(0.15 * f)
	end
	return pose
end

local function floater(state: State, now: number): Pose
	local move = clamp(state.speed / (state.height * 2), 0, 1.3)
	local t = now + state.seed
	local h = state.height
	local pose: Pose = {
		Body = CFrame.new(0, sin(t * 1.5) * 0.06 * h, 0) * CFrame.Angles(-0.18 * move, sin(t * 0.7) * 0.08, 0),
		Head = CFrame.Angles(sin(t * 1.5 + 0.6) * 0.05, sin(t * 0.5) * 0.2, 0),
		LeftArm = CFrame.Angles(0.15 + sin(t * 1.5) * 0.1, 0, -0.12 - sin(t * 1.2) * 0.08),
		RightArm = CFrame.Angles(0.15 + sin(t * 1.5 + 1) * 0.1, 0, 0.12 + sin(t * 1.2) * 0.08),
		LeftForearm = rx(0.25),
		RightForearm = rx(0.25),
		Tail = CFrame.Angles(0.2 * move + sin(t * 2) * 0.12, sin(t * 1.6) * 0.25, 0),
		LeftWing = CFrame.Angles(0, -0.2 - sin(t * 4) * 0.2, 0),
		RightWing = CFrame.Angles(0, 0.2 + sin(t * 4) * 0.2, 0),
		Cape = rx(0.1 + 0.3 * move + sin(t * 2.2) * 0.06),
	}
	local windup, strike, w = attackProgress(state, now)
	if w > 0 then
		local shape = state.attackShape
		local over: Pose
		if shape == "Projectile" then
			over = {
				Body = rx(0.08 * windup - 0.15 * strike),
				RightArm = CFrame.Angles(1.4 + 0.2 * windup - 0.2 * strike, 0, 0.1),
				RightForearm = rx(0.1),
				LeftArm = CFrame.Angles(0.9 * windup, 0, -0.3),
			}
		else
			-- Novas and summons: rise with both arms raised, then thrust down.
			local up = 2.6 * windup - (if shape == "Summon" then 0 else 1.8 * strike)
			over = {
				Body = CFrame.new(0, (0.12 * windup - 0.1 * strike) * h, 0) * rx(0.15 * windup),
				LeftArm = CFrame.Angles(up, 0, -0.4),
				RightArm = CFrame.Angles(up, 0, 0.4),
				Head = rx(0.25 * windup - 0.2 * strike),
			}
		end
		blend(pose, over, w)
	end
	local f = flinch(state, now)
	if f ~= 0 then
		pose.Body = (pose.Body :: CFrame) * rx(-0.25 * f)
	end
	return pose
end

local function post(state: State, now: number): Pose
	-- Wobbles like a spring when hit.
	local t = now - state.hitAt
	local angle = if t >= 0 and t < 1.5 then 0.12 * exp(-t * 4) * sin(t * 16) else 0
	return { Body = CFrame.Angles(angle, 0, angle * 0.6) }
end

local RIGS: { [string]: (State, number) -> Pose } = {
	Biped = biped,
	Quadruped = quadruped,
	Slime = slime,
	Spider = spider,
	Crab = crab,
	Floater = floater,
	Post = post,
}

-- The root bone of each rig (the joint that hangs off the HumanoidRootPart).
CreatureAnimator.ROOTS = {
	Biped = "Hips",
	Quadruped = "Body",
	Slime = "Body",
	Spider = "Body",
	Crab = "Body",
	Floater = "Body",
	Post = "Body",
}

function CreatureAnimator.supports(rig: string): boolean
	return RIGS[rig] ~= nil
end

-- The pose for this frame. Dead creatures topple over (the root bone tips and sinks).
function CreatureAnimator.pose(state: State, now: number): Pose
	local poser = RIGS[state.rig]
	if not poser then
		return {}
	end
	local pose = poser(state, now)
	local deadAt = state.deadAt
	if deadAt then
		local d = ease((now - deadAt) / DEATH_SECONDS)
		local root = CreatureAnimator.ROOTS[state.rig]
		local fall = if state.rig == "Biped" or state.rig == "Floater"
			then CFrame.new(0, -0.35 * state.height * d, 0.2 * state.height * d) * rx(-1.3 * d)
			else CFrame.new(0, -0.15 * state.height * d, 0) * CFrame.Angles(0, 0, 1.3 * d)
		pose[root] = fall * (pose[root] or IDENTITY)
	end
	return pose
end

return CreatureAnimator
