class_name Puppet
extends Node3D
## Game side of a puppet made with puppet.py, for Godot 4. Same behaviour and same numbers as web/puppet.js.
##
##   var girl := Puppet.new(); add_child(girl); girl.setup("res://personaje.glb", "res://personaje.json")
##   girl.look = Vector2(0.4, 0.1)   girl.expression("smile")   girl.say("Hola")   girl.play("sip")   girl.set_variant("mouth", "smile")
##
## Order of work in every frame: clip -> look, blink, mouth, expression on top of it -> springs (hair) on top of everything.

signal clip_finished(clip: String)

var spec := {}
var look := Vector2.ZERO            ## where the character looks, -1..1, right and up positive
var voice := -1.0                   ## 0..1 loudness of a voice track; below 0 = not used
var wind := 1.0
var springs_on := true
var clip := ""
var mood := ""
var offsets := {}                   ## free additions from the game: offsets["head"] = {"roll": 5.0, "x": 0.0}
var skeleton: Skeleton3D
var player: AnimationPlayer

var _bone := {}
var _shape := {}                    # blend shape name -> [[MeshInstance3D, index], ...]
var _variant := {}
var _face := {}
var _now := {}
var _eye := Vector2.ZERO
var _head := Vector2.ZERO
var _blinks: Array[Dictionary] = []
var _springs: Array[Dictionary] = []
var _speech := {}
var _mouth := {"on": 0.0, "open": 0.0, "wide": 0.0}
var _time := 0.0
var _idle := ""
var _force := {}
const VOWELS := {"a": "aáàâäãå", "e": "eéèêë", "i": "iíìîïy", "o": "oóòôöõø", "u": "uúùûü"}
const OPEN := {"a": 1.0, "e": 0.7, "i": 0.45, "o": 0.8, "u": 0.5}
const WIDE := {"a": 0.0, "e": 0.6, "i": 1.0, "o": -0.7, "u": -1.0}
const STOP := ".,;:!?…。、！？\n"


func setup(glb: String, json: String) -> void:
	spec = JSON.parse_string(FileAccess.get_file_as_string(json))
	var scene: Node = (load(glb) as PackedScene).instantiate()
	add_child(scene)
	skeleton = scene.find_children("*", "Skeleton3D", true, false)[0]
	player = scene.find_children("*", "AnimationPlayer", true, false)[0]
	player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	player.deterministic = true
	for i in skeleton.get_bone_count():
		_bone[skeleton.get_bone_name(i)] = i
	var order: Array = spec["order"]
	for m: MeshInstance3D in scene.find_children("*", "MeshInstance3D", true, false):
		var n := order.find(String(m.name))
		for s in m.mesh.get_surface_count():
			var mat := m.mesh.surface_get_material(s).duplicate() as BaseMaterial3D
			mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
			mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED      # the layers are drawn in order; they only test their depth against the scenery
			mat.cull_mode = BaseMaterial3D.CULL_DISABLED
			mat.texture_repeat = false
			mat.render_priority = clampi(n + 1, -128, 127)
			m.set_surface_override_material(s, mat)
		m.extra_cull_margin = 1.0
		for k in m.get_blend_shape_count():
			var name_k := String((m.mesh as ArrayMesh).get_blend_shape_name(k))
			if not _shape.has(name_k):
				_shape[name_k] = []
			_shape[name_k].append([m, k])
	for c: String in spec["clips"]:
		if player.has_animation(c):
			player.get_animation(c).loop_mode = Animation.LOOP_LINEAR if spec["clips"][c]["loop"] else Animation.LOOP_NONE
			if spec["clips"][c]["loop"] and _idle == "":
				_idle = c
	player.animation_finished.connect(func(c: String) -> void:
		if clip == c:
			play(_idle)
		clip_finished.emit(c))
	for g: String in spec.get("variants", {}):
		_variant[g] = spec["variants"][g].keys()[0]
	for b: Dictionary in spec.get("blinks", []):
		var d := b.duplicate()
		d["next"] = 1.0 + randf() * 2.0
		d["t"] = -1.0
		d["v"] = 0.0
		_blinks.append(d)
	for s: Dictionary in spec.get("springs", []):
		var links: Array[Dictionary] = []
		for i in s["bones"].size():
			var axis := Vector3(s["tip"][0], s["tip"][1], 0) / float(spec["px_per_m"])
			if i + 1 < s["bones"].size():
				axis = skeleton.get_bone_rest(_bone[s["bones"][i + 1]]).origin
			links.append({"bone": _bone[s["bones"][i]], "axis": axis, "started": false})
		var e := s.duplicate()
		e["links"] = links
		_springs.append(e)
	if spec.has("expressions"):
		expression(spec["expressions"].keys()[0])
	play(_idle, 0.0)


# ---------------------------------------------------------------- what the game calls
func set_variant(group: String, value: String) -> void:
	if spec.get("variants", {}).get(group, {}).has(value):
		_variant[group] = value


func expression(value: String) -> void:
	var e: Dictionary = spec.get("expressions", {}).get(value, {})
	if e.is_empty():
		return
	mood = value
	_face = e.get("values", {})
	for g: String in e.get("variants", {}):
		set_variant(g, e["variants"][g])


func play(value: String, fade := 0.25) -> void:
	if player.has_animation(value):
		clip = value
		player.stop(true) if player.current_animation == value else null
		player.play(value, fade)


func say(text: String, per_second := 24.0) -> float:      ## the mouth speaks the text; returns the seconds it takes
	_speech = {"text": text, "rate": per_second, "t": 0.0, "from": 0, "left": 0.0, "long": 1.0, "vowel": "", "size": 1.0, "shut": false}
	return text.length() / per_second


func hush() -> void:
	_speech = {}
	voice = -1.0


func force_shape(shape: String, value: float) -> void:      ## holds a blend shape or a blink from the game, 0 = let go
	_force[shape] = value


# ---------------------------------------------------------------- every frame
func _process(delta: float) -> void:
	if skeleton:
		advance(minf(delta, 0.1))


func advance(dt: float) -> void:
	_time += dt
	skeleton.reset_bone_poses()
	for k: String in _shape:
		for q: Array in _shape[k]:
			q[0].set_blend_shape_value(q[1], 0.0)
	player.advance(dt)
	for k: String in _keys(_face, _now):
		_now[k] = _to(_now.get(k, 0.0), _face.get(k, 0.0), 12, dt)
	# look: the eyes get there first, the head follows
	var L: Dictionary = spec.get("look", {})
	var busy := 0.25 if spec["clips"].get(clip, {}).get("quiet", false) else 1.0
	look = look.clamp(-Vector2.ONE, Vector2.ONE)
	_eye = Vector2(_to(_eye.x, look.x, 18, dt), _to(_eye.y, look.y, 18, dt))
	_head = Vector2(_to(_head.x, look.x * busy, 5, dt), _to(_head.y, look.y * busy, 5, dt))
	for t: Dictionary in L.get("turn", []):
		_turn(t["bone"], _head.x * t.get("yaw", 0.0), -_head.y * t.get("pitch", 0.0), _head.x * t.get("roll", 0.0))
	for t: Dictionary in L.get("move", []):
		_move(t["bone"], clampf(_eye.x - _head.x * 0.35, -1, 1) * t["x"], clampf(_eye.y - _head.y * 0.35, -1, 1) * t["y"])
	for t: Dictionary in spec.get("faceBones", []):
		var v: float = _now.get(t["value"], 0.0)
		if v != 0.0:
			_move(t["bone"], t.get("x", 0.0) * v, -t.get("y", 0.0) * v)
			_turn(t["bone"], 0, 0, t.get("roll", 0.0) * v)
	# mouth: while the character speaks, the speech takes the opening and the shape of the lips from the expression; the smile stays
	var goal := _syllable(dt)
	var talk: Dictionary = spec.get("talk", {})
	_mouth["on"] = _to(_mouth["on"], 0.0 if goal.is_empty() else 1.0, 14, dt)
	_mouth["open"] = _to(_mouth["open"], goal.get("open", 0.0), 20, dt)
	_mouth["wide"] = _to(_mouth["wide"], goal.get("wide", 0.0), 12, dt)
	var face := _now.duplicate()
	if talk.has("open"):
		var lips := {"open": _mouth["open"] * talk.get("amount", 0.6), "wide": maxf(0.0, _mouth["wide"]), "round": maxf(0.0, -_mouth["wide"])}
		for k: String in lips:
			if talk.has(k):
				face[talk[k]] = face.get(talk[k], 0.0) * (1.0 - _mouth["on"]) + lips[k] * _mouth["on"]
	# blink
	var shapes := {}
	for b in _blinks:
		if b["t"] < 0.0:
			b["next"] -= dt
			if b["next"] < 0.0:
				b["t"] = 0.0
				b["next"] = 0.25 if randf() < 0.15 else randf_range(b["every"][0], b["every"][1])
		var v := 0.0
		if b["t"] >= 0.0:
			b["t"] += dt
			var c: float = b.get("close", 0.07)
			var h: float = b.get("hold", 0.04)
			var o: float = b.get("open", 0.14)
			v = b["t"] / c if b["t"] < c else (1.0 if b["t"] < c + h else 1.0 - (b["t"] - c - h) / o)
			if v <= 0.0:
				b["t"] = -1.0
				v = 0.0
		v = maxf(v, _force.get(b.get("shape", b.get("variant", "")), 0.0))
		b["v"] = v
		if b.has("shape"):
			shapes[b["shape"]] = maxf(shapes.get(b["shape"], 0.0), v)
	for from: Dictionary in [face, _force]:
		for k: String in from:
			if _shape.has(k):
				shapes[k] = maxf(shapes.get(k, 0.0), from[k])
	for k: String in shapes:
		for q: Array in _shape.get(k, []):
			q[0].set_blend_shape_value(q[1], maxf(q[0].get_blend_shape_value(q[1]), shapes[k]))
	# variants: eyes of the cat, drawn mouths... only one bone of each group is shown
	var shown := _variant.duplicate()
	if not goal.is_empty() and talk.has("map"):
		var drawn: String = talk["map"].get("closed" if _mouth["open"] < 0.3 else goal["vowel"], "")
		if drawn != "":
			shown[talk["variant"]] = drawn
	for b in _blinks:
		if b.has("variant") and b["v"] > 0.5:
			shown[b["variant"]] = b["to"]
	var owned: Array = spec["clips"].get(clip, {}).get("variants", [])
	for g: String in spec.get("variants", {}):
		if not owned.has(g):
			for k: String in spec["variants"][g]:
				skeleton.set_bone_pose_scale(_bone[spec["variants"][g][k]], Vector3.ONE * (1.0 if shown[g] == k else 0.001))
	for n: String in offsets:
		var o: Dictionary = offsets[n]
		_turn(n, o.get("yaw", 0.0), o.get("pitch", 0.0), o.get("roll", 0.0))
		_move(n, o.get("x", 0.0), o.get("y", 0.0))
	if springs_on:
		for s in _springs:
			for l: Dictionary in s["links"]:
				_spring(s, l, dt)


func _keys(a: Dictionary, b: Dictionary) -> Array:
	var r := a.keys()
	for k: String in b:
		if not a.has(k):
			r.append(k)
	return r


func _to(from: float, to: float, speed: float, dt: float) -> float:      # same result at any frame rate
	return from + (to - from) * (1.0 - exp(-speed * dt))


func _turn(n: String, yaw: float, pitch: float, roll: float) -> void:
	var i: int = _bone[n]
	var b := Basis(Vector3.BACK, deg_to_rad(-roll)) * Basis(Vector3.UP, deg_to_rad(yaw)) * Basis(Vector3.RIGHT, deg_to_rad(pitch))
	skeleton.set_bone_pose_rotation(i, skeleton.get_bone_pose_rotation(i) * b.get_rotation_quaternion())


func _move(n: String, x: float, y: float) -> void:
	var i: int = _bone[n]
	skeleton.set_bone_pose_position(i, skeleton.get_bone_pose_position(i) + Vector3(x, y, 0) / float(spec["px_per_m"]))


func _vowel(c: String) -> String:      # letter -> vowel, "" = consonant; other alphabets: any letter opens the mouth
	c = c.to_lower()
	for v: String in VOWELS:
		if VOWELS[v].contains(c):
			return v
	var n := c.unicode_at(0)
	return "aeo"[n % 3] if n > 0x2ff and not STOP.contains(c) and not (n >= 0x2000 and n < 0x2c00) and not (n >= 0x3000 and n < 0x3040) and n < 0xd800 else ""


## What the mouth goes to now, or nothing in silence. It opens once per syllable at the pace of a person (talk.syllable seconds), even if the text is written faster: then
## it says one of every few vowels. Between two syllables it half closes; it closes at a comma, at a stop and before m, b, p.
func _syllable(dt: float) -> Dictionary:
	if _speech.is_empty():
		if voice < 0.0:
			return {}
		return {"open": clampf((voice - 0.05) * 1.4, 0, 1), "wide": 0.0, "vowel": "e" if voice < 0.45 else ("o" if voice < 0.65 else "a")}
	var s := _speech
	var text: String = s["text"]
	s["t"] += dt
	s["left"] -= dt
	if s["left"] <= 0.0:
		var part := text.substr(s["from"], maxi(0, int(s["t"] * s["rate"]) + 1 - s["from"]))
		var first := ""
		var said := 0
		while said < part.length() and not STOP.contains(part[said]):
			var silent := part[said].to_lower() == "u" and said > 0 and "qgQG".contains(part[said - 1]) and said + 1 < part.length() and "eéiíEÉIÍ".contains(part[said + 1])
			if first == "" and not silent:
				first = _vowel(part[said])
			said += 1
		s["vowel"] = first
		if first != "":
			var words := part.left(said).to_lower()
			s["size"] = 0.75 + 0.25 * randf()
			s["shut"] = words.contains("m") or words.contains("b") or words.contains("p")
			s["long"] = spec.get("talk", {}).get("syllable", 0.22) * (0.85 + 0.3 * randf())
			s["left"] = s["long"]
			s["from"] += said
		elif said < part.length():
			s["left"] = 0.12 if ",、".contains(part[said]) else 0.25
			s["from"] += said + 1
		elif s["from"] + part.length() >= text.length():
			_speech = {}
			return {}
	if s["vowel"] == "":
		return {"open": 0.0, "wide": 0.0, "vowel": "closed"}
	var valley := 0.0 if s["shut"] else 0.3
	return {"open": OPEN[s["vowel"]] * s["size"] * (1.0 if s["left"] > s["long"] * 0.45 else valley), "wide": WIDE[s["vowel"]], "vowel": s["vowel"]}


func _spring(s: Dictionary, l: Dictionary, dt: float) -> void:
	var steps := maxi(1, ceili(dt * 60.0))
	var h := dt / steps
	var bone: int = l["bone"]
	var parent := skeleton.get_bone_parent(bone)
	var base := skeleton.global_transform * (skeleton.get_bone_global_pose(parent) if parent >= 0 else Transform3D.IDENTITY)
	var rest := skeleton.get_bone_pose_rotation(bone)
	var head := base * skeleton.get_bone_pose_position(bone)
	var pq := base.basis.get_rotation_quaternion() * rest
	var size: float = l["axis"].length() * global_transform.basis.get_scale().x
	var aim := (pq * (l["axis"] as Vector3).normalized()).normalized()
	if not l["started"] or (l["pos"] as Vector3).distance_to(head) > size * 4.0:
		l["pos"] = head + aim * size
		l["old"] = l["pos"]
		l["started"] = true
	var pos: Vector3 = l["pos"]
	var old: Vector3 = l["old"]
	var gust: float = wind * s.get("wind", 0.0) * (sin(_time * 1.7 + head.y * 9.0) + 0.6 * sin(_time * 2.9 + head.x * 7.0)) * size
	var limit := deg_to_rad(s.get("limit", 25.0))
	for k in steps:
		var vel := (pos - old) * exp(-float(s.get("drag", 6.0)) * h)
		old = pos
		pos += vel + (head + aim * size - pos) * float(s.get("stiffness", 60.0)) * h * h
		pos += Vector3(gust, -float(s.get("gravity", 0.0)) * size, 0) * h * h
		var dir := (pos - head).normalized()
		var ang := dir.angle_to(aim)
		if ang > limit:
			dir = dir.lerp(aim, 1.0 - limit / ang).normalized()
		pos = head + dir * size
	l["pos"] = pos
	l["old"] = old
	var local := (pq.inverse() * ((pos - head) / size)).normalized()
	skeleton.set_bone_pose_rotation(bone, rest * Quaternion((l["axis"] as Vector3).normalized(), local))
