; Optional Inno Setup installer template for Airlock on Windows 10/11 (unsigned preview)
[Setup]
AppName=Airlock
AppVersion=1.1.0
DefaultDirName={autopf}\Airlock
DefaultGroupName=Airlock
OutputBaseFilename=Airlock-Setup-1.1.0
Compression=lzma2
SolidCompression=yes

[Files]
Source: "..\dist\Airlock\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Airlock"; Filename: "{app}\Airlock.exe"
