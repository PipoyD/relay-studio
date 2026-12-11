"""Write the PyInstaller Windows version resource and print the executable name."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src' / 'relay_studio'))
import relay_update as u

def main():
    out = Path(sys.argv[1])
    a, b, c, final, rc = u.version_tuple(u.VERSION)
    nums = (a, b, c, 0 if final else rc)
    out.write_text(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={nums}, prodvers={nums}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040C04B0', [
      StringStruct('CompanyName', 'PipoyD'),
      StringStruct('FileDescription', 'Relay Studio'),
      StringStruct('FileVersion', '{u.BUILD_LABEL}'),
      StringStruct('ProductName', 'Relay Studio'),
      StringStruct('ProductVersion', '{u.BUILD_LABEL}'),
      StringStruct('OriginalFilename', '{u.EXE_NAME}')])]),
    VarFileInfo([VarStruct('Translation', [0x040C, 1200])])
  ]
)
""", encoding='utf-8')
    print(u.EXE_NAME[:-4])

if __name__ == '__main__':
    main()
