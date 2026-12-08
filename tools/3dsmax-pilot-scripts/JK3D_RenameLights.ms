﻿-- =====================================================================
--  JK3DStudio VR — Автопереименование света и подсветки по комнатам (v0.3)
--  1) Источники света        -> LIGHT_<КОМНАТА>_<№>
--  2) Подсветка (объекты со светящимся материалом CoronaLightMtl и т.п.)
--                            -> LED_<КОМНАТА>_<№>
--  Комната определяется по полу ROOM_<комната>_FLOOR под объектом.
--  Отмена всего: Ctrl+Z.
-- =====================================================================
(
	fn roomKey f = (
		local s = toUpper f.name
		if matchPattern s pattern:"ROOM_*" do s = substring s 6 -1   -- убираем только префикс
		local i = findString s "_FLOOR"
		if i != undefined then substring s 1 (i - 1) else s
	)
	fn areaOf f = (f.max.x - f.min.x) * (f.max.y - f.min.y)

	fn floorUnder p floors = (
		local best = undefined, bestA = 1e30
		local r = ray [p.x, p.y, p.z + 10.0] [0, 0, -1]
		for f in floors do (
			local h = try (intersectRay f r) catch undefined
			if h != undefined and areaOf f < bestA do (bestA = areaOf f; best = f)
		)
		if best == undefined do (
			for f in floors do (
				if p.x >= f.min.x and p.x <= f.max.x and p.y >= f.min.y and p.y <= f.max.y and areaOf f < bestA do (
					bestA = areaOf f; best = f
				)
			)
		)
		best
	)

	-- светящийся материал? (CoronaLightMtl, VRayLightMtl и т.п., в том числе внутри Multi/Sub)
	fn isEmissiveMat m = (
		if m == undefined then false
		else if classOf m == Multimaterial then (
			local res = false
			for sm in m.materialList where isEmissiveMat sm do res = true
			res
		)
		else matchPattern ((classOf m) as string) pattern:"*LightMtl*"
	)

	fn cmpPos a b = (
		local pa = a.center, pb = b.center
		if abs (pa.y - pb.y) > 300 then (if pa.y > pb.y then -1 else 1)
		else (if pa.x < pb.x then -1 else 1)
	)

	fn renameSet objs prefix floors keys counts = (
		local outside = 0
		for o in objs do (
			local f = floorUnder o.center floors
			local k = if f != undefined then roomKey f else (outside += 1; "OUT")
			local tag = prefix + k
			local idx = findItem keys tag
			if idx == 0 do (append keys tag; append counts 0; idx = keys.count)
			counts[idx] += 1
			o.name = tag + "_" + (formattedPrint counts[idx] format:"02d")
		)
		outside
	)

	local floors = for o in geometry where matchPattern o.name pattern:"ROOM_*_FLOOR*" collect o
	local lts = for o in lights where superClassOf o == light collect o
	local leds = for o in geometry where not (matchPattern o.name pattern:"ROOM_*") and isEmissiveMat o.material collect o

	clearListener()
	actionMan.executeAction 0 "40472"
	if floors.count == 0 then
		format "[!] Нет полов ROOM_..._FLOOR — сначала переименуйте полы.\n"
	else (
		qsort lts cmpPos
		qsort leds cmpPos
		local keys = #(), counts = #()
		local out1 = 0, out2 = 0
		undo "JK3D: переименовать свет и подсветку" on (
			out1 = renameSet lts "LIGHT_" floors keys counts
			out2 = renameSet leds "LED_" floors keys counts
		)
		format "==============================================\n"
		format " JK3DStudio VR — источников света: %, подсветки: %\n" lts.count leds.count
		format "==============================================\n"
		for i = 1 to keys.count do format "  %_..  : %\n" keys[i] counts[i]
		if out1 + out2 > 0 do
			format "\n  [!] % объект(ов) не над полом — названы ..._OUT_.. (проверьте)\n" (out1 + out2)
		if leds.count == 0 do
			format "\n  [i] Подсветка со светящимся материалом не найдена.\n      Если подсветка в квартире есть — пришлите скриншот её материала.\n"
		format "\n  Отменить всё: Ctrl+Z\n"
	)
	ok
)
