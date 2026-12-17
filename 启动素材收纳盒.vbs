Option Explicit
Dim shell, files, base, command
Set shell = CreateObject("WScript.Shell")
Set files = CreateObject("Scripting.FileSystemObject")
base = files.GetParentFolderName(WScript.ScriptFullName)
shell.CurrentDirectory = base
command = Chr(34) & base & "\.venv\Scripts\pythonw.exe" & Chr(34) & " " & Chr(34) & base & "\gif_saver.py" & Chr(34)
shell.Run command, 0, False
