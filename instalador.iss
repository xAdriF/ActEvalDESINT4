; ============================================================
;  Instalador de Neon Snake - Inno Setup 6.3 o superior
;  Compilar con:  ISCC.exe instalador.iss
;  Con otra versión:  ISCC.exe /DMyAppVersion=1.2.0 instalador.iss
; ============================================================

#define MyAppName      "Neon Snake"
#define MyAppExeName   "NeonSnake.exe"
#define MyAppPublisher "AdriF"
#define MyAppURL       "https://github.com/tu-usuario/neon-snake"

; Si no se pasa /DMyAppVersion por línea de comandos, usa esta
#ifndef MyAppVersion
  #define MyAppVersion "1.0.0"
#endif

[Setup]
; Identificador único de la app (no lo cambies entre versiones)
AppId={{8F3A2C14-5B7D-4E96-A1C0-3D9E7F2B6A48}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
VersionInfoVersion={#MyAppVersion}

; Carpeta de instalación y grupo del menú Inicio
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes

; Aspecto del asistente
WizardStyle=modern
SetupIconFile=assets\icono.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}

; Salida: carpeta "installer" con el nombre NeonSnake_Setup_1.0.0.exe
OutputDir=installer
OutputBaseFilename=NeonSnake_Setup_{#MyAppVersion}

; Compresión
Compression=lzma2
SolidCompression=yes

; Instalación nativa de 64 bits (Program Files, no Program Files (x86))
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; Todo el contenido de la carpeta generada por PyInstaller
Source: "dist\NeonSnake\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
; Acceso directo en el menú Inicio, uno para desinstalar y otro opcional en el escritorio
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Desinstalar {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
; Casilla final "Ejecutar Neon Snake" al terminar la instalación
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
