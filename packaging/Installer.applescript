on run
    set backend to quoted form of (POSIX path of (path to resource "manage.sh"))
    set cmd to "/bin/bash " & backend & " "
    set inventory to do shell script cmd & "status"
    set choices to {"Resolve", "Premiere", "Both"}
    set suggested to "Resolve"
    if inventory does not contain "Premiere Pro missing" then
        set suggested to "Premiere"
        if inventory does not contain "Resolve missing" then set suggested to "Both"
    end if
    set hosts to choose from list choices with title "CHROMA 1.2.5" with prompt inventory & return & return & "Choose the editors to manage." default items {suggested}
    if hosts is false then return
    set targetHost to item 1 of hosts
    set detected to paragraphs of (do shell script cmd & "versions")
    repeat with editorName in {"Resolve", "Premiere"}
        if targetHost is "Both" or targetHost is (contents of editorName) then
            set candidates to {}
            repeat with itemName in detected
                if itemName starts with (contents of editorName) then set end of candidates to contents of itemName
            end repeat
            if (count candidates) > 1 then
                set chosen to choose from list candidates with prompt "Choose the version you plan to use. All versions of this editor share a plug-in directory."
                if chosen is false then return
            end if
        end if
    end repeat
    set actionList to choose from list {"Install", "Update", "Repair", "Uninstall"} with title "CHROMA 1.2.5" with prompt "Close the selected editors. Replaced files will be backed up. Your projects and presets are kept."
    if actionList is false then return
    set operation to item 1 of actionList
    display dialog operation & " CHROMA for " & targetHost & "?" buttons {"Cancel", operation} default button 1 with title "CHROMA 1.2.5"
    set progress total steps to 2
    set progress completed steps to 1
    set progress description to operation & " for " & targetHost
    set progress additional description to "Verifying files and backing up previous versions…"
    try
        set resultText to do shell script cmd & operation & " " & targetHost
    on error reason
        display alert "CHROMA could not complete the operation" message reason as critical
        return
    end try
    set progress completed steps to 2
    display dialog resultText buttons {"Done"} default button 1 with title "CHROMA 1.2.5"
end run
