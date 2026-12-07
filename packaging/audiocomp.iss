; Installateur Windows d'audiocomp (Inno Setup 6).
; Construit par packaging\build_windows.ps1 après PyInstaller ; produit
; dist\audiocomp-<version>-setup.exe.

#define AppVersion GetEnv("AUDIOCOMP_VERSION")
#if AppVersion == ""
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{8E3C2A51-6D4B-4F7A-9B2E-5A1C3D7F9E20}
AppName=audiocomp
AppVersion={#AppVersion}
AppVerName=audiocomp {#AppVersion}
AppPublisher=Yacine Boufala
AppPublisherURL=https://github.com/Mockingbird01001/audio-compression
DefaultDirName={autopf}\audiocomp
DefaultGroupName=audiocomp
DisableProgramGroupPage=yes
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=audiocomp-{#AppVersion}-setup
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\audiocomp.exe
LicenseFile=..\LICENSE
Compression=lzma2/ultra64
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\audiocomp\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\audiocomp"; Filename: "{app}\audiocomp.exe"
Name: "{autodesktop}\audiocomp"; Filename: "{app}\audiocomp.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\audiocomp.exe"; Description: "{cm:LaunchProgram,audiocomp}"; Flags: nowait postinstall skipifsilent
