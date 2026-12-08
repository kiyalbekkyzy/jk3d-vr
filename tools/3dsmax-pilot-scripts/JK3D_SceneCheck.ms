-- =====================================================================
--  JK3DStudio VR — Проверка сцены перед экспортом в Unreal (v0.2)
--  3ds Max 2024+ · запуск: Scripting > Run Script... > JK3D_SceneCheck.ms
--  Скрипт НИЧЕГО не меняет в сцене: только проверяет и пишет отчёт.
--  Отчёт: окно MAXScript Listener (F11) + файл <имя_сцены>_JK3D_check.txt
-- =====================================================================
(
	local rep = stringStream ""
	local nWarn = 0
	local nInfo = 0
	local problems = #()

	fn addLn s = (format "%\n" s to:rep)
	fn warn s obj: = (
		nWarn += 1
		format "  [!] %\n" s to:rep
		if obj != unsupplied and isValidNode obj do appendIfUnique problems obj
	)
	fn good s = (format "  [OK] %\n" s to:rep)
	fn note s = (nInfo += 1; format "  [i] %\n" s to:rep)
	fn hasPrefix nm pfx = matchPattern nm pattern:(pfx + "*") ignoreCase:true
	fn hasTag nm tag = matchPattern nm pattern:("*" + tag + "*") ignoreCase:true
	fn mm v = (units.formatValue v)

	local movPrefixes = #("DOOR_", "WIN_", "PART_", "FRONT_", "DRAWER_")

	addLn "=============================================="
	addLn " JK3DStudio VR — проверка сцены"
	addLn (" Файл: " + maxFileName + "   Дата: " + localTime)
	addLn "=============================================="

	-- 1. Единицы измерения -------------------------------------------
	addLn "\n1. Единицы измерения"
	if units.SystemType == #millimeters and units.SystemScale == 1.0 then
		good "System Unit = 1 мм"
	else
		warn ("System Unit сейчас: " + (units.SystemScale as string) + " " + (units.SystemType as string) + " — стандарт JK3DStudio: 1 Unit = 1 мм (в готовой сцене НЕ меняйте, просто учтите)")

	-- 2. Положение сцены -----------------------------------------------
	addLn "\n2. Положение сцены (у начала координат)"
	local geo = for o in geometry where not o.isHidden and classOf o != Targetobject collect o
	if geo.count == 0 then warn "В сцене нет видимой геометрии"
	else (
		local mn = geo[1].min, mx = geo[1].max
		for o in geo do (
			mn = [amin mn.x o.min.x, amin mn.y o.min.y, amin mn.z o.min.z]
			mx = [amax mx.x o.max.x, amax mx.y o.max.y, amax mx.z o.max.z]
		)
		local c = (mn + mx) / 2.0
		local distXY = length [c.x, c.y]
		if distXY > (units.decodeValue "50m") then
			warn ("Центр сцены далеко от 0,0: " + mm distXY + " — сдвиньте квартиру к началу координат")
		else good ("Центр сцены рядом с 0,0 (" + mm distXY + ")")
		addLn ("  Габариты сцены: " + mm (mx.x - mn.x) + " x " + mm (mx.y - mn.y) + " x " + mm (mx.z - mn.z))
	)

	-- 3. Комнаты (полы) -------------------------------------------------
	addLn "\n3. Комнаты: полы ROOM_<комната>_FLOOR"
	local floors = for o in geometry where hasPrefix o.name "ROOM_" and hasTag o.name "_FLOOR" collect o
	if floors.count == 0 then
		warn "Не найдено ни одного пола ROOM_..._FLOOR — без них не посчитаются комнаты и площади"
	else (
		good (floors.count as string + " пол(ов) комнат")
		for f in floors do (
			if abs f.min.z > (units.decodeValue "50mm") do
				warn ("Пол " + f.name + " не на уровне Z = 0 (низ на " + mm f.min.z + ")") obj:f
		)
	)

	-- 4. Подвижные элементы: двери, окна, перегородки, фасады, ящики ----
	addLn "\n4. Подвижные элементы (DOOR_ WIN_ PART_ FRONT_ DRAWER_)"
	local movs = #()
	for o in objects where superClassOf o == GeometryClass do (
		for p in movPrefixes where hasPrefix o.name p do (appendIfUnique movs o)
	)
	if movs.count == 0 then
		warn "Не найдено ни одного подвижного элемента по стандарту имён"
	else (
		good (movs.count as string + " подвижных элементов")
		for p in movPrefixes do (
			local n = 0
			for o in movs where hasPrefix o.name p do n += 1
			if n > 0 do addLn ("     " + p + " : " + n as string)
		)
	)
	-- 4a. pivot на петле
	for o in movs do (
		local nm = o.name
		if hasTag nm "_FIX" or hasPrefix nm "DRAWER_" or hasTag nm "_SLIDE" do continue
		local mn = o.min, mx = o.max, pv = o.pivot
		local sx = mx.x - mn.x, sy = mx.y - mn.y, sz = mx.z - mn.z
		if hasTag nm "_UP" or hasTag nm "_DOWN" then (
			-- подъёмная / опускная: ось вверху или внизу
			local edgeZ = if hasTag nm "_UP" then mx.z else mn.z
			if abs (pv.z - edgeZ) > (amax (sz * 0.08) (units.decodeValue "20mm")) do
				warn (nm + ": pivot должен быть на " + (if hasTag nm "_UP" then "верхней" else "нижней") + " кромке (ось подъёма)") obj:o
		) else (
			-- распашная / складная: ось на вертикальной кромке по ширине
			local w = amax sx sy
			local d = if sx >= sy then amin (abs (pv.x - mn.x)) (abs (pv.x - mx.x)) else amin (abs (pv.y - mn.y)) (abs (pv.y - mx.y))
			if d > (amax (w * 0.08) (units.decodeValue "30mm")) do
				warn (nm + ": pivot не на петле (" + mm d + " от края) — Hierarchy > Affect Pivot Only, поставьте на кромку с петлями") obj:o
		)
		-- полотно слито с коробкой / корпусом? (подозрительно толстый объект)
		local thick = amin sx sy
		if (hasPrefix nm "DOOR_" or hasPrefix nm "FRONT_" or hasPrefix nm "PART_") and thick > (units.decodeValue "120mm") do
			warn (nm + ": толщина " + mm thick + " — похоже, полотно / фасад слиты с коробкой или корпусом. Нужен отдельный объект") obj:o
	)
	-- 4b. подсказка о шаблонах техник
	local noTech = for o in movs where not (hasTag o.name "_L_" or hasTag o.name "_R_" or hasTag o.name "_SLIDE" or hasTag o.name "_FOLD" or hasTag o.name "_UP" or hasTag o.name "_DOWN" or hasTag o.name "_FIX" or hasPrefix o.name "DRAWER_") collect o
	if noTech.count > 0 do
		note (noTech.count as string + " элемент(ов) без техники в имени — плагин попробует определить сам, иначе разметите вручную в Unreal")

	-- 5. Свет -----------------------------------------------------------
	addLn "\n5. Источники света LIGHT_<комната>_<№>"
	local lts = for o in lights where superClassOf o == light collect o
	if lts.count == 0 then note "Источников света нет — в Unreal будет только солнце"
	else (
		local bad = for l in lts where not hasPrefix l.name "LIGHT_" collect l
		good (lts.count as string + " источников света")
		if bad.count > 0 do (
			warn (bad.count as string + " источник(ов) без префикса LIGHT_ — не попадут в группы по комнатам")
			for l in bad do appendIfUnique problems l
		)
	)

	-- 6. Варианты отделки -------------------------------------------------
	addLn "\n6. Варианты отделки VAR_A_ / VAR_B_ / VAR_C_"
	local nA = 0, nB = 0, nC = 0
	for o in objects do (
		if hasPrefix o.name "VAR_A_" do nA += 1
		if hasPrefix o.name "VAR_B_" do nB += 1
		if hasPrefix o.name "VAR_C_" do nC += 1
	)
	if nA + nB + nC == 0 then note "Вариантов отделки нет (необязательно)"
	else addLn ("  A: " + nA as string + "   B: " + nB as string + "   C: " + nC as string)

	-- 7. Объекты, которые Datasmith переносит плохо ----------------------
	addLn "\n7. Прокси, Scatter, волосы / мех"
	local risky = 0
	for o in objects do (
		local cls = (classOf o) as string
		if matchPattern cls pattern:"*Proxy*" or matchPattern cls pattern:"*Scatter*" do (
			warn (o.name + " (" + cls + ") — переведите в обычную геометрию (Editable Poly)") obj:o
			risky += 1
		)
		if superClassOf o == GeometryClass do (
			for m in o.modifiers where matchPattern ((classOf m) as string) pattern:"*Hair*" do (
				warn (o.name + ": модификатор " + ((classOf m) as string) + " — замените на обычную геометрию") obj:o
				risky += 1
			)
		)
	)
	if risky == 0 do good "Проблемных объектов нет"

	-- 8. Текстуры больше 4K ---------------------------------------------
	addLn "\n8. Текстуры (рекомендуется до 4096 px)"
	local big = 0
	local maps = #()
	try (join maps (getClassInstances BitmapTexture)) catch ()
	try (join maps (getClassInstances CoronaBitmap)) catch ()
	for m in maps do (
		local fname = try (m.filename) catch undefined
		if classOf fname == String and fname != "" and (doesFileExist fname) do (
			try (
				local bi = getBitmapInfo fname
				if bi != undefined and (bi[3] > 4096 or bi[4] > 4096) do (
					big += 1
					note ("Текстура " + bi[3] as string + "x" + bi[4] as string + ": " + filenameFromPath fname)
				)
			) catch ()
		)
	)
	if big == 0 then good "Текстур больше 4K нет" else warn (big as string + " текстур(ы) больше 4K — уменьшите для VR")

	-- 9. Скрытые объекты --------------------------------------------------
	addLn "\n9. Скрытые объекты"
	local hid = for o in objects where o.isHidden collect o
	if hid.count > 0 then note (hid.count as string + " скрытых объектов — при экспорте «Visible objects» они не попадут в Unreal")
	else good "Скрытых объектов нет"

	-- Итог -----------------------------------------------------------------
	addLn "\n=============================================="
	addLn (" ИТОГ: предупреждений " + nWarn as string + ", замечаний " + nInfo as string)
	if nWarn == 0 then addLn " Сцена готова к экспорту в Unreal (Datasmith > Export)."
	else addLn " Исправьте [!] и запустите проверку снова. Проблемные объекты выделены в сцене."
	addLn "=============================================="

	-- вывод
	local txt = rep as string
	clearListener()
	format "%" txt
	actionMan.executeAction 0 "40472"  -- открыть MAXScript Listener
	local dir = if maxFilePath != "" then maxFilePath else (getDir #temp + "\\")
	local base = if maxFileName != "" then getFilenameFile maxFileName else "untitled"
	local outPath = dir + base + "_JK3D_check.txt"
	local f = try (createFile outPath encoding:#utf8) catch (createFile outPath)
	if f != undefined do (format "%" txt to:f; close f)
	format "\nОтчёт сохранён: %\n" outPath
	local sel = for o in problems where isValidNode o collect o
	if sel.count > 0 do select sel
	ok
)
