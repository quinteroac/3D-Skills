extends Node3D
## Drop this project into Godot 4.4+. Listen for cue and call play_state from the game.
signal cue(id: String, data: Dictionary)
signal state_changed(id: String)

var actor := Puppet.new()
var game: Dictionary
var current := ""
var state: Dictionary
var elapsed := 0.0
var speed := 1.0
var paused := false
var camera := Camera3D.new()
var caption := Label.new()
var choices := HBoxContainer.new()


func _ready() -> void:
	game = JSON.parse_string(FileAccess.get_file_as_string("res://game.json"))
	add_child(actor)
	actor.setup("res://scene.glb", "res://scene.json")
	actor.set_process(false)
	# The controller decides what follows a one-shot, including holding its last pose.
	for connection in actor.player.animation_finished.get_connections():
		actor.player.animation_finished.disconnect(connection["callable"])
	add_child(camera)
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.size = float(actor.spec["canvas"][1]) / float(actor.spec["px_per_m"])
	camera.position.z = 10.0
	camera.current = true
	var ui := CanvasLayer.new()
	add_child(ui)
	var panel := PanelContainer.new()
	ui.add_child(panel)
	panel.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE)
	panel.offset_top = -66.0
	var row := HBoxContainer.new()
	panel.add_child(row)
	row.add_child(caption)
	caption.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	caption.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	row.add_child(choices)
	play_state(game["initial"], 0.0)


func play_state(id: String, fade := -1.0) -> void:
	if not game["states"].has(id):
		push_error("Unknown scene state " + id)
		return
	current = id
	state = game["states"][id]
	elapsed = 0.0
	paused = false
	actor.play(id, float(state.get("fade", 0.22)) if fade < 0 else fade)
	if state.has("expression"):
		actor.expression(state["expression"])
	caption.text = state.get("text", "")
	for child in choices.get_children():
		child.queue_free()
	for choice: Dictionary in state.get("choices", []):
		var button := Button.new()
		button.text = choice["text"]
		button.pressed.connect(play_state.bind(choice["to"]))
		choices.add_child(button)
	state_changed.emit(id)
	_events(-1, 0)


func _events(start: float, finish: float) -> void:
	for event: Dictionary in state.get("events", []):
		if start < event["at"] and event["at"] <= finish:
			cue.emit(event["id"], event)


func _process(delta: float) -> void:
	if paused or current.is_empty():
		return
	var dt := clampf(delta * speed, 0.0, 0.1)
	var duration := float(state["seconds"])
	var before := elapsed
	elapsed += dt
	actor.advance(dt)
	_events(before, minf(duration, elapsed))
	if elapsed >= duration:
		if state.get("loop", false):
			elapsed = fmod(elapsed, duration)
			_events(-1, elapsed)
		elif state.has("next"):
			play_state(state["next"])
		else:
			paused = true
