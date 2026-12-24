extends Node3D
## The same small scene as web/demo.js, for Godot 4: scenery, puppet, dialogue with choices, touch zones. Everything comes from scene.json.
## Checks without a person:  godot --path project -- --shot out.png --t 1.6 --clip sip --look 0.5,-0.2 --expr smile --shape blink:1,mouth_open:0.5 --set eyes:shut --ui 1 --line hello

var S: Dictionary
var girl: Puppet
var camera: Camera3D
var home: Vector3
var target: Vector3
var cam := Vector2.ZERO
var line := {}
var shown := 0.0
var wait := 0.0
var label: Label
var who: Label
var choices: HBoxContainer


func _ready() -> void:
	S = JSON.parse_string(FileAccess.get_file_as_string("res://scene.json"))
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color(S.get("color", "#87b5d8"))
	add_child(env)
	if ResourceLoader.exists("res://background.glb"):
		var bg: Node3D = (load("res://background.glb") as PackedScene).instantiate()
		add_child(bg)
		for m: MeshInstance3D in bg.find_children("*", "MeshInstance3D", true, false):
			for i in m.mesh.get_surface_count():
				var mat := (m.mesh.surface_get_material(i) as BaseMaterial3D).duplicate() as BaseMaterial3D
				mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
				mat.cull_mode = BaseMaterial3D.CULL_DISABLED
				m.set_surface_override_material(i, mat)
	girl = Puppet.new()
	add_child(girl)
	girl.setup("res://puppet.glb", "res://puppet.json")
	girl.position = _v3(S["puppet"]["position"])
	girl.scale = Vector3.ONE * float(S["puppet"].get("scale", 1))
	camera = Camera3D.new()
	camera.fov = S["camera"]["fov"]
	add_child(camera)
	home = _v3(S["camera"]["position"])
	target = _v3(S["camera"]["target"])
	_place_camera()
	var args := OS.get_cmdline_user_args()
	if args.has("--shot"):
		_shot(args)
		return
	_ui()
	if S.has("first"):
		go(S["first"])


func _v3(a: Array) -> Vector3:
	return Vector3(a[0], a[1], a[2])


func _place_camera() -> void:
	var m: Array = S["camera"].get("move", [0, 0])
	camera.position = home + Vector3(cam.x * m[0], cam.y * m[1], 0)
	camera.look_at(target)


func _unit() -> float:      # screen pixels per pixel of the master drawing
	var a := camera.unproject_position(girl.global_position)
	var b := camera.unproject_position(girl.global_position + Vector3.UP)
	return absf(a.y - b.y) * girl.scale.x / float(girl.spec["px_per_m"])


func _bone_on_screen(n: String) -> Vector2:
	return camera.unproject_position(girl.skeleton.global_transform * girl.skeleton.get_bone_global_pose(girl.skeleton.find_bone(n)).origin)


func _process(delta: float) -> void:
	if not girl or OS.get_cmdline_user_args().has("--shot"):
		return
	var mouse := get_viewport().get_mouse_position()
	var size := get_viewport().get_visible_rect().size
	var d := (mouse - _bone_on_screen(S.get("face", "head"))) / (_unit() * float(S.get("lookRange", 900)))
	girl.look = Vector2(d.x, -d.y)
	cam = cam.lerp(Vector2(mouse.x / size.x * 2.0 - 1.0, 1.0 - mouse.y / size.y * 2.0).clamp(-Vector2.ONE, Vector2.ONE), 1.0 - exp(-2.5 * delta))
	_place_camera()
	if line.has("text") and shown < line["text"].length():
		if wait > 0.0:
			wait -= delta
			if wait <= 0.0:
				girl.say(line["text"], 28)
		else:
			shown += delta * 28.0
			label.visible_characters = int(shown)
			if shown >= line["text"].length():
				_offer()


func _unhandled_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT and girl:
		for t: Dictionary in S.get("touch", []):
			if (e.position as Vector2).distance_to(_bone_on_screen(t["bone"])) < float(t["radius"]) * _unit():
				girl.play(t["play"])
				return


# ---------------------------------------------------------------- dialogue
func go(id: String) -> void:
	line = S["lines"][id]
	if line.has("expression"):
		girl.expression(line["expression"])
	if line.has("play"):
		girl.play(line["play"])
	who.text = line.get("who", S.get("who", ""))
	label.text = line["text"]
	label.visible_characters = 0
	shown = 0.0
	wait = maxf(float(line.get("delay", 0.0)), 0.001)
	for c in choices.get_children():
		c.queue_free()


func _offer() -> void:
	label.visible_characters = -1
	var options: Array = line.get("choices", [{"text": "…", "to": line["to"]}] if line.has("to") else [])
	for c: Dictionary in options:
		var b := Button.new()
		b.text = c["text"]
		b.add_theme_font_size_override("font_size", 22)
		var st := StyleBoxFlat.new()
		st.bg_color = Color("#7d5bb0")
		st.set_corner_radius_all(8)
		st.set_content_margin_all(10)
		b.add_theme_stylebox_override("normal", st)
		b.pressed.connect(go.bind(c["to"]))
		choices.add_child(b)


func _ui() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	var col := VBoxContainer.new()
	col.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE, Control.PRESET_MODE_MINSIZE, 24)
	col.grow_vertical = Control.GROW_DIRECTION_BEGIN
	layer.add_child(col)
	choices = HBoxContainer.new()
	choices.alignment = BoxContainer.ALIGNMENT_END
	choices.add_theme_constant_override("separation", 12)
	col.add_child(choices)
	var box := PanelContainer.new()
	var st := StyleBoxFlat.new()
	st.bg_color = Color("#fbf9f6")
	st.set_corner_radius_all(14)
	st.set_content_margin_all(22)
	box.add_theme_stylebox_override("panel", st)
	box.custom_minimum_size.y = 130
	col.add_child(box)
	var inner := VBoxContainer.new()
	box.add_child(inner)
	who = Label.new()
	who.add_theme_color_override("font_color", Color("#7d5bb0"))
	who.add_theme_font_size_override("font_size", 20)
	inner.add_child(who)
	label = Label.new()
	label.add_theme_color_override("font_color", Color("#1d1b2e"))
	label.add_theme_font_size_override("font_size", 26)
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	inner.add_child(label)


# ---------------------------------------------------------------- a fixed moment as a picture
func _shot(args: PackedStringArray) -> void:
	var o := {}
	for i in range(0, args.size() - 1, 2):
		o[args[i].trim_prefix("--")] = args[i + 1]
	girl.set_process(false)
	for b in girl._blinks:
		b["next"] = 1e9
	if o.has("expr"):
		girl.expression(o["expr"])
	if o.has("set"):
		girl.set_variant(o["set"].get_slice(":", 0), o["set"].get_slice(":", 1))
	if o.has("shape"):
		for q: String in o["shape"].split(","):
			girl.force_shape(q.get_slice(":", 0), float(q.get_slice(":", 1)))
	if o.has("look"):
		girl.look = Vector2(float(o["look"].get_slice(",", 0)), float(o["look"].get_slice(",", 1)))
	girl.springs_on = o.get("springs", "1") != "0"
	if o.has("clip"):
		girl.play(o["clip"], 0.0)
	if o.get("ui", "0") == "1" and S.has("first"):
		_ui()
		go(o.get("line", S["first"]))
		_offer()
	var n := int(round((float(o.get("t", "0")) + (0.0 if o.has("clip") else 1.0)) * 60.0))
	for i in n:
		girl.advance(1.0 / 60.0)
	await get_tree().process_frame
	await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(o["shot"])
	print("saved ", o["shot"])
	get_tree().quit()
