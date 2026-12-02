-- BeatInfo: выставляет темп и тональность в открытом проекте Logic Pro через UI Scripting.
-- Требует: Системные настройки → Конфиденциальность → Универсальный доступ → разрешить Терминал/BeatInfo.
-- Вызов: osascript logic_apply.applescript <bpm> <root> <major|minor>
--        osascript logic_apply.applescript dump

property tempoNames : {"tempo", "темп"}
property keyNames : {"key", "тональность", "ключ"}
property maxDepth : 7

on run argv
	if (count of argv) is 0 then error "Нет аргументов"
	-- Logic НЕ запускаем: работаем только с уже открытым проектом
	tell application "System Events"
		set procNames to name of every process
		if procNames does not contain "Logic Pro" then error "NOLOGIC: Logic Pro не запущен — открой проект и нажми ещё раз"
		set frontmost of process "Logic Pro" to true
	end tell
	delay 0.4

	if item 1 of argv is "dump" then return my dumpUI()

	set bpm to item 1 of argv
	set keyRoot to item 2 of argv
	set keyMode to item 3 of argv
	set pyExe to "/usr/bin/python3"
	if (count of argv) > 3 then set pyExe to item 4 of argv
	set report to ""

	-- ТЕМП
	set tEl to my findElement(tempoNames)
	if tEl is missing value then
		set report to report & "темп: поле не найдено (запусти --dump-ui); "
	else
		set report to report & "темп: " & my setTempo(tEl, bpm, pyExe) & "; "
	end if

	-- ТОНАЛЬНОСТЬ
	set kEl to my findElement(keyNames)
	if kEl is missing value then
		set report to report & "ключ: поле не найдено"
	else
		set report to report & "ключ: " & my setKey(kEl, keyRoot, keyMode)
	end if
	return report
end run

-- Поиск элемента в главном окне Logic по description/help/title
on findElement(names)
	tell application "System Events" to tell process "Logic Pro"
		set w to front window
	end tell
	return my walk(w, names, 0)
end findElement

on walk(el, names, depth)
	if depth > maxDepth then return missing value
	tell application "System Events"
		try
			set kids to UI elements of el
		on error
			return missing value
		end try
		repeat with k in kids
			set d to ""
			try
				set d to (description of k) as text
			end try
			try
				if d is "" or d is "missing value" then set d to (help of k) as text
			end try
			set r to ""
			try
				set r to role of k
			end try
			if r is in {"AXSlider", "AXTextField", "AXPopUpButton", "AXButton", "AXStaticText", "AXIncrementor"} then
				repeat with n in names
					if d is (n as text) or d starts with ((n as text) & " ") then return k -- сравнение в AppleScript регистронезависимое
				end repeat
			end if
			set found to my walk(k, names, depth + 1)
			if found is not missing value then return found
		end repeat
	end tell
	return missing value
end walk

on setTempo(el, bpm, pyExe)
	tell application "System Events"
		-- 1) прямое присвоение значения
		try
			set value of el to bpm
			delay 0.2
			if (value of el as text) starts with (bpm as text) then return "OK " & bpm
		end try
		-- 2) двойной клик по полю + ввод числа
		try
			set {x, y} to position of el
			set {w, h} to size of el
			set cx to x + w / 2
			set cy to y + h / 2
			do shell script quoted form of pyExe & " -c 'import sys,Quartz as Q;x,y=float(sys.argv[1]),float(sys.argv[2])
for n in (1,2):
  for t in (Q.kCGEventLeftMouseDown,Q.kCGEventLeftMouseUp):
    e=Q.CGEventCreateMouseEvent(None,t,(x,y),0);Q.CGEventSetIntegerValueField(e,Q.kCGMouseEventClickState,n);Q.CGEventPost(Q.kCGHIDEventTap,e)' " & cx & " " & cy
			delay 0.3
			keystroke "a" using command down
			keystroke (bpm as text)
			key code 36 -- Return
			return "OK (ввод) " & bpm
		on error errMsg
			return "не удалось: " & errMsg
		end try
	end tell
end setTempo

on setKey(el, keyRoot, keyMode)
	-- Варианты названий пунктов меню в разных версиях/локализациях Logic
	set m to keyMode
	set cands to {keyRoot & " " & m, keyRoot & " " & my capital(m), keyRoot & my modeShort(m), keyRoot & " " & my modeRu(m)}
	tell application "System Events" to tell process "Logic Pro"
		try
			click el
			delay 0.4
		on error errMsg
			return "клик не прошёл: " & errMsg
		end try
		-- ищем открытое меню
		try
			set mn to menu 1 of el
		on error
			try
				set mn to menu 1 of front window
			on error
				key code 53
				return "меню не открылось — выставь вручную: " & keyRoot & " " & m
			end try
		end try
		set ok to my pickMenu(mn, cands, keyRoot, m)
		if ok is "" then
			key code 53
			return "пункт не найден — выставь вручную: " & keyRoot & " " & m
		end if
		return "OK " & ok
	end tell
end setKey

-- Выбор пункта: сначала точное имя, потом подменю «Major/Minor» → нота
on pickMenu(mn, cands, keyRoot, m)
	tell application "System Events"
		repeat with c in cands
			try
				click menu item (c as text) of mn
				return c as text
			end try
		end repeat
		-- структура «Major ▸ C, C#…» / «Мажор ▸ …»
		repeat with sub in {my capital(m), m, my modeRu(m), my capital(my modeRu(m))}
			try
				click menu item keyRoot of menu 1 of menu item (sub as text) of mn
				return keyRoot & " " & m
			end try
		end repeat
	end tell
	return ""
end pickMenu

on dumpUI()
	tell application "System Events" to tell process "Logic Pro"
		set out to "Окно: " & (name of front window) & linefeed
		set all to entire contents of front window
		repeat with k in all
			try
				set r to role of k
				if r is in {"AXSlider", "AXTextField", "AXPopUpButton", "AXButton", "AXStaticText"} then
					set d to ""
					try
						set d to description of k as text
					end try
					set v to ""
					try
						set v to value of k as text
					end try
					if d is not "" and d is not "missing value" then set out to out & r & " | " & d & " | " & v & linefeed
				end if
			end try
		end repeat
	end tell
	return out
end dumpUI

on capital(s)
	if s is "minor" then return "Minor"
	if s is "major" then return "Major"
	if s is "минор" then return "Минор"
	if s is "мажор" then return "Мажор"
	return s
end capital

on modeShort(m)
	if m is "minor" then return "m"
	return ""
end modeShort

on modeRu(m)
	if m is "minor" then return "минор"
	return "мажор"
end modeRu
