[Setup]
AppId={{C1C5CFD7-EC83-4CF4-9859-9AB986924ED5}
AppName=ICT Monitoring Agent
AppVersion=1.0.1
AppPublisher=Intelligent ICT Maintenance System
DefaultDirName={localappdata}\Programs\ICT Monitoring Agent
DefaultGroupName=ICT Monitoring Agent
OutputDir=output
OutputBaseFilename=ICT-Monitoring-Agent-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\ICT-Monitoring-Agent.exe

[Files]
Source: "..\dist\ICT-Monitoring-Agent\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"
Name: "autostart"; Description: "Start monitoring when I sign in"

[Icons]
Name: "{group}\ICT Monitoring Agent"; Filename: "{app}\ICT-Monitoring-Agent.exe"
Name: "{group}\Pause monitoring"; Filename: "{app}\ICT-Monitoring-Agent.exe"; Parameters: "--stop"
Name: "{userdesktop}\ICT Monitoring Agent"; Filename: "{app}\ICT-Monitoring-Agent.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "ICTMonitoringAgent"; ValueData: """{app}\ICT-Monitoring-Agent.exe"" --startup"; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\ICT-Monitoring-Agent.exe"; Description: "Open ICT Monitoring Agent"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\ICT-Monitoring-Agent.exe"; Parameters: "--stop"; Flags: waituntilterminated
