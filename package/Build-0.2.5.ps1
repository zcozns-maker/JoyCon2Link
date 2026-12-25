$ErrorActionPreference = 'Stop'
$py="$env:LOCALAPPDATA\Python\pythoncore-3.14-64\python.exe"
& $py tools/check_credits.py
if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
@"
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
root=Path('dist-0.2.5/JoyCon2Link')
out=Path('package/payload-0.2.5.zip')
assert (root / 'JoyCon2Link.exe').is_file()
with ZipFile(out, 'w', ZIP_DEFLATED, compresslevel=6) as z:
    for p in sorted(root.rglob('*')):
        if p.is_file():
            z.write(p,p.relative_to(root).as_posix())
    for name in ('README.md', 'LICENSE', 'NOTICE', 'CREDITS.md', 'core/CREDITS.md'):
        z.write(name)
with ZipFile(out) as z:
    assert z.testzip() is None
    for name in ('LICENSE', 'NOTICE', 'CREDITS.md', 'core/CREDITS.md'):
        assert z.read(name) == Path(name).read_bytes()
    assert z.read('_internal/patches/Lichii-JoyCon2Link-Direct.patch') == Path('patches/Lichii-JoyCon2Link-Direct.patch').read_bytes()
    assert z.read('_internal/joycon2link.toml') == Path('joycon2link.toml').read_bytes()
    print(f'Verified {len(z.namelist())} files.')
"@ | & $py -
if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
$out='package\JoyCon2Link-Setup-0.2.5-Windows-x64.exe'
& 'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe' /nologo /target:winexe /win32icon:build\joycon2link.ico /platform:x64 /optimize+ "/out:$out" /reference:System.Windows.Forms.dll /reference:System.IO.Compression.dll /reference:Microsoft.CSharp.dll /resource:package\payload-0.2.5.zip,payload.zip package\Setup.0.2.5.cs
if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
Get-FileHash 'package\JoyCon2Link-Setup-0.2.5-Windows-x64.exe' -Algorithm SHA256 | Select-Object -ExpandProperty Hash
