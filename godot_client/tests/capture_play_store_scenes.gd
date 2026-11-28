extends SceneTree
## Renders 5 real in-engine 3D scenes (`2560x1600` & `1024x1024`) from `WorldController` + `AvatarRig`
## into `godot_client/build/raw_scene_*.png` for Google Play Store listing screenshots, feature graphic, and icon.

func _wait_render_frames(count: int = 4) -> void:
	for _i in range(count):
		await process_frame
		RenderingServer.force_draw(false)

func _initialize() -> void:
	await process_frame
	var out_dir := ProjectSettings.globalize_path("res://build")
	DirAccess.make_dir_recursive_absolute(out_dir)

	var sv := SubViewport.new()
	sv.size = Vector2i(2560, 1600)
	sv.own_world_3d = true
	sv.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	sv.msaa_3d = Viewport.MSAA_4X
	root.add_child(sv)

	var wc := WorldController.new()
	sv.add_child(wc)
	await process_frame
	wc.set_process(false)
	wc.set_physics_process(false)

	# Configure Ella (Local Host Rig) + 2 Invited Friends (Maya & Leo)
	wc.self_rig.set_player_identity("peer_ella", "ella", "Ella", "host")
	wc.self_rig.apply_avatar_appearance({
		"avatarMode": "stylized",
		"bodyType": "female",
		"hairStyle": "twin_pigtails",
		"hairColor": "#fbbf24",
		"topStyle": "glam_gown",
		"topColor": "#ec4899",
		"bottomStyle": "pleated_skirt",
		"bottomColor": "#f472b6",
		"shoeStyle": "runway_heels",
		"shoeColor": "#fdf2f8",
		"hat": "crown",
		"hatColor": "#fbbf24",
		"fabricFinish": "glitter"
	})
	wc.self_rig.set_companions("baby_crystal_dragon", "")

	var maya_rig := AvatarRig.new()
	wc.add_child(maya_rig)
	maya_rig.set_player_identity("peer_maya", "maya", "Maya", "friend")
	maya_rig.apply_avatar_appearance({
		"avatarMode": "stylized",
		"bodyType": "female",
		"hairStyle": "katey_long",
		"hairColor": "#38bdf8",
		"topStyle": "puff_blouse",
		"topColor": "#a855f7",
		"bottomStyle": "pleated_skirt",
		"bottomColor": "#38bdf8",
		"shoeStyle": "platform_boots",
		"shoeColor": "#f8fafc",
		"hat": "tiara",
		"hatColor": "#e0f2fe",
		"fabricFinish": "satin"
	})
	maya_rig.set_companions("cloud_puppy", "starlight_board")

	var leo_rig := AvatarRig.new()
	wc.add_child(leo_rig)
	leo_rig.set_player_identity("peer_leo", "leo", "Leo", "friend")
	leo_rig.apply_avatar_appearance({
		"avatarMode": "stylized",
		"bodyType": "male",
		"hairStyle": "tech_crop",
		"hairColor": "#3b2516",
		"topStyle": "tech_jacket",
		"topColor": "#38bdf8",
		"bottomStyle": "tech_pants",
		"bottomColor": "#334155",
		"shoeStyle": "flight_boots",
		"shoeColor": "#1e293b",
		"accessory": "aviators",
		"accessoryColor": "#fbbf24",
		"fabricFinish": "matte"
	})
	leo_rig.set_companions("shadow_kitty", "")

	# Populate rich furnished cottage blocks on Sunset Plot #1 + Plaza props
	var cottage_blocks := [
		{"x": 49, "y": 1, "z": -24, "kind": "bed", "color": "#f472b6", "rot": 0},
		{"x": 52, "y": 1, "z": -22, "kind": "sofa", "color": "#38bdf8", "rot": 0},
		{"x": 54, "y": 1, "z": -22, "kind": "crystal_lamp", "color": "#fbbf24", "rot": 0, "open": true},
		{"x": 52, "y": 1, "z": -25, "kind": "rug", "color": "#c084fc", "rot": 0},
		{"x": 55, "y": 1, "z": -24, "kind": "dining_table", "color": "#fef08a", "rot": 0}
	]
	for x in range(47, 58):
		for z in [-28, -19]:
			if z == -19 and (x == 51 or x == 52 or x == 53):
				continue
			for y in range(1, 5):
				cottage_blocks.append({"x": x, "y": y, "z": z, "kind": "block", "color": "#fce7f3" if y < 4 else "#f472b6", "rot": 0})
	for z in range(-27, -19):
		for x in [47, 57]:
			for y in range(1, 5):
				cottage_blocks.append({"x": x, "y": y, "z": z, "kind": "block", "color": "#e0f2fe" if y < 4 else "#38bdf8", "rot": 0})

	wc._on_welcome_snapshot({
		"type": "welcome_snapshot",
		"worldName": "Ella's World",
		"homes": [
			{"plotId": "plot_1", "defaultName": "🏡 Sunset Plot #1", "customTitle": "👑 Ella's Starlight Villa", "ownerUsername": "ella", "ownerDisplayName": "Ella", "doorLocked": false, "mailboxPos": [52.0, 0.0, -16.2]},
			{"plotId": "plot_2", "defaultName": "🌸 Rosewater Villa", "ownerUsername": "maya", "ownerDisplayName": "Maya", "doorLocked": false, "mailboxPos": [79.0, 0.0, -16.2]}
		],
		"blocks": cottage_blocks
	})

	# --- SHOT 1: Starlight Plaza, Sky Obby Rainbow Towers & Friends ---
	wc._set_zone_visibility(WorldController.ZONE_PLAZA)
	wc.world_env.environment.background_color = Color("#38bdf8")
	wc.sun_light.light_color = Color("#fffbeb")
	wc.sun_light.light_energy = 1.32
	wc.self_rig.position = Vector3(-1.8, 0.0, -5.2)
	wc.self_rig.rotation.y = 0.28
	wc.self_rig.set_motion_and_emote("idle", "wave")
	maya_rig.position = Vector3(2.4, 0.25, -6.2)
	maya_rig.rotation.y = -0.35
	maya_rig.set_motion_and_emote("walk", "cheer")
	leo_rig.position = Vector3(0.4, 1.7, -16.4)
	leo_rig.rotation.y = 0.1
	leo_rig.set_motion_and_emote("run", "")
	wc.main_camera.fov = 56.0
	wc.main_camera.look_at_from_position(Vector3(0.8, 4.6, 4.8), Vector3(0.0, 3.8, -18.0), Vector3.UP)
	await _wait_render_frames(5)
	sv.get_texture().get_image().save_png(out_dir.path_join("raw_scene_1.png"))
	print("[SHOT 1] Saved raw_scene_1.png")

	# --- SHOT 2: Dress-to-Impress Couture Runway Show (Golden Sunset) ---
	wc.world_env.environment.background_color = Color("#fda4af")
	wc.sun_light.light_color = Color("#fed7aa")
	wc.sun_light.light_energy = 1.38
	wc.self_rig.position = Vector3(-24.0, 0.56, 8.2)
	wc.self_rig.rotation.y = 0.0
	wc.self_rig.set_motion_and_emote("idle", "pose")
	maya_rig.set_companions("cloud_puppy", "")
	maya_rig.position = Vector3(-22.2, 0.52, 2.4)
	maya_rig.rotation.y = 0.18
	maya_rig.set_motion_and_emote("walk", "peace")
	leo_rig.position = Vector3(-25.8, 0.52, 0.5)
	leo_rig.rotation.y = -0.22
	leo_rig.set_motion_and_emote("idle", "cheer")
	wc.main_camera.fov = 52.0
	wc.main_camera.look_at_from_position(Vector3(-23.2, 3.35, 16.4), Vector3(-24.0, 2.0, 1.5), Vector3.UP)
	await _wait_render_frames(5)
	sv.get_texture().get_image().save_png(out_dir.path_join("raw_scene_2.png"))
	print("[SHOT 2] Saved raw_scene_2.png")

	# --- SHOT 3: Claimable Homes, Co-Op Voxel Furniture & Stargate Portal ---
	wc.world_env.environment.background_color = Color("#60a5fa")
	wc.sun_light.light_color = Color("#fef9c3")
	wc.sun_light.light_energy = 1.28
	wc.self_rig.position = Vector3(50.2, 0.0, -14.2)
	wc.self_rig.rotation.y = -0.32
	wc.self_rig.set_motion_and_emote("idle", "wave")
	maya_rig.set_companions("cloud_puppy", "starlight_board")
	maya_rig.position = Vector3(54.2, 0.25, -14.8)
	maya_rig.rotation.y = 0.35
	maya_rig.set_motion_and_emote("idle", "dance")
	leo_rig.position = Vector3(52.0, 0.0, -20.5)
	leo_rig.rotation.y = 0.0
	leo_rig.set_motion_and_emote("idle", "cheer")
	wc.main_camera.fov = 56.0
	wc.main_camera.look_at_from_position(Vector3(52.8, 5.2, -7.2), Vector3(52.0, 1.8, -22.5), Vector3.UP)
	await _wait_render_frames(5)
	sv.get_texture().get_image().save_png(out_dir.path_join("raw_scene_3.png"))
	print("[SHOT 3] Saved raw_scene_3.png")

	# --- SHOT 4: Shadow Rift Mortal Arena & Co-Op Obsidian Dragon Boss ---
	wc._set_zone_visibility(WorldController.ZONE_ARENA)
	wc.world_env.environment.background_color = Color("#1e0918")
	wc.sun_light.light_color = Color("#fdba74")
	wc.sun_light.light_energy = 1.25
	wc._on_world_event({
		"type": "arena_mobs",
		"mobs": [
			{"id": "mob_golem_1", "kind": "rift_golem", "x": -6.5, "y": 0.2, "z": -13.5, "ry": 0.4, "hp": 8, "maxHp": 8},
			{"id": "mob_spider_1", "kind": "lava_spider", "x": 6.2, "y": 0.2, "z": -12.8, "ry": -0.5, "hp": 4, "maxHp": 4},
			{"id": "mob_wraith_1", "kind": "shadow_wraith", "x": 3.8, "y": 0.8, "z": -17.5, "ry": -0.2, "hp": 5, "maxHp": 5}
		],
		"boss": {
			"active": true,
			"hp": 26,
			"maxHp": 30,
			"x": 0.0,
			"y": 0.6,
			"z": -22.5,
			"shockwaves": [
				{"id": 1, "x": 0.0, "z": -22.5, "radius": 5.5},
				{"id": 2, "x": 0.0, "z": -22.5, "radius": 10.5}
			]
		}
	})
	wc.self_rig.position = Vector3(-2.2, 0.28, -5.2)
	wc.self_rig.rotation.y = PI - 0.18
	wc.self_rig.set_motion_and_emote("idle", "cheer")
	leo_rig.position = Vector3(2.3, 0.28, -5.6)
	leo_rig.rotation.y = PI + 0.2
	leo_rig.set_motion_and_emote("run", "")
	maya_rig.position = Vector3(0.0, 0.2, 8.0)
	wc.main_camera.fov = 58.0
	wc.main_camera.look_at_from_position(Vector3(0.0, 6.2, 4.2), Vector3(0.0, 2.2, -21.0), Vector3.UP)
	await _wait_render_frames(5)
	sv.get_texture().get_image().save_png(out_dir.path_join("raw_scene_4.png"))
	print("[SHOT 4] Saved raw_scene_4.png")

	# --- SHOT 5: Square Hero Portrait for Icon & Feature Graphic (`1024x1024`) ---
	sv.size = Vector2i(1024, 1024)
	wc._set_zone_visibility(WorldController.ZONE_PLAZA)
	wc.world_env.environment.background_color = Color("#1e1b4b")
	wc.sun_light.light_color = Color("#fef3c7")
	wc.sun_light.light_energy = 1.45
	wc.self_rig.position = Vector3(-24.0, 0.56, 8.2)
	wc.self_rig.rotation.y = 0.08
	wc.self_rig.set_motion_and_emote("idle", "wave")
	maya_rig.visible = false
	leo_rig.visible = false
	wc.main_camera.fov = 40.0
	wc.main_camera.look_at_from_position(Vector3(-23.85, 2.55, 11.45), Vector3(-24.0, 2.15, 8.2), Vector3.UP)
	await _wait_render_frames(5)
	sv.get_texture().get_image().save_png(out_dir.path_join("raw_icon_hero.png"))
	print("[SHOT 5] Saved raw_icon_hero.png")

	sv.queue_free()
	await process_frame
	AvatarRig.release_shared_caches()
	quit(0)
