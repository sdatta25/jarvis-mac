-- Jarvis.app: stays open (icon in the Dock) while JARVIS runs.
-- Click it: start JARVIS, or bring the HUD back. Quit it (right-click > Quit): JARVIS shuts down.
property jarvisDir : "__JARVIS_DIR__" -- filled in by build_app.sh
property misses : 0

on hudUp()
	try
		set code to do shell script "curl -s -o /dev/null -w '%{http_code}' --max-time 1 http://localhost:8765/state"
		return code is "200"
	end try
	return false
end hudUp

on showHUD()
	do shell script "open -na 'Google Chrome' --args --app=http://localhost:8765 || open http://localhost:8765"
end showHUD

on run
	if hudUp() then
		showHUD()
	else
		-- opened like a double-click, so Terminal (which has the permissions) owns JARVIS, not this app
		do shell script "open -a Terminal " & quoted form of (jarvisDir & "/app/jarvis.command")
		delay 2
		try
			tell application "Terminal" to set miniaturized of front window to true
		end try
	end if
	set misses to 0
end run

on reopen
	if hudUp() then
		showHUD()
	else
		run
	end if
end reopen

on idle
	if hudUp() then
		set misses to 0
	else
		set misses to misses + 1
		if misses > 24 then quit
	end if
	return 5
end idle

on quit
	try
		do shell script "pkill -f '[u]v run jarvis.py'; pkill -f '[p]ython.*jarvis.py'; true"
	end try
	continue quit
end quit
