"""Generate a reversible source diff for Eden or Eglantine. Check-only by default."""
from pathlib import Path
import argparse
import difflib
import subprocess

HERE = Path(__file__).resolve().parent
PORTS = {"Eden":26774, "Eglantine":26775}
FILES = ("ucl_receiver.h","ucl_direct.h","ucl_direct.cpp")


def insert_once(text, marker, lines):
    if text.count(marker) != 1:
        raise ValueError(f"Unexpected source layout near {marker!r}. No changes.")
    return text.replace(marker,marker+"\n"+lines)


def register(text):
    for marker, addition in [
        ('#include "input_common/drivers/udp_client.h"', '#include "input_common/drivers/ucl_direct.h"'),
        ('        RegisterEngine("cemuhookudp", udp_client);','        RegisterEngine("ucl_direct", ucl_direct);'),
        ('        UnregisterEngine(udp_client);','        UnregisterEngine(ucl_direct);'),
        ('        devices.insert(devices.end(), udp_devices.begin(), udp_devices.end());',
         '        auto ucl_devices = ucl_direct->GetInputDevices();\n        devices.insert(devices.end(), ucl_devices.begin(), ucl_devices.end());'),
        ('        if (engine == udp_client->GetEngineName()) {\n            return udp_client;\n        }',
         '        if (engine == ucl_direct->GetEngineName()) {\n            return ucl_direct;\n        }'),
        ('        if (engine == udp_client->GetEngineName()) {\n            return true;\n        }',
         '        if (engine == ucl_direct->GetEngineName()) {\n            return true;\n        }'),
        ('        udp_client->BeginConfiguration();','        ucl_direct->BeginConfiguration();'),
        ('        udp_client->EndConfiguration();','        ucl_direct->EndConfiguration();'),
        ('    std::shared_ptr<CemuhookUDP::UDPClient> udp_client;', '    std::shared_ptr<UclDirect> ucl_direct;')]:
        text=insert_once(text,marker,addition)
    return text


def cmake(text, target, modules):
    text=insert_once(text,"    drivers/udp_client.h",
                     "    drivers/ucl_direct.h\n    drivers/ucl_direct.cpp\n    drivers/ucl_receiver.h")
    flags = f"UCL_DIRECT_PORT={PORTS[target]}" + (" UCL_EDEN_MODULES=1" if modules else "")
    if "BOOST_ASIO_VERSION_NAMESPACE=eglantine_input_asio" in text:
        text=text.replace("SOURCE drivers/udp_client.cpp APPEND PROPERTY COMPILE_DEFINITIONS BOOST_ASIO_VERSION_NAMESPACE=eglantine_input_asio",
                          "SOURCE drivers/udp_client.cpp drivers/ucl_direct.cpp APPEND PROPERTY COMPILE_DEFINITIONS BOOST_ASIO_VERSION_NAMESPACE=eglantine_input_asio")
    marker = "add_library(input_common STATIC"
    if text.count(marker) != 1:
        raise ValueError("Unsupported input library definition")
    return text.replace(marker, "set_property(SOURCE drivers/ucl_direct.cpp APPEND PROPERTY COMPILE_DEFINITIONS "+flags+")\n"+marker)


def generate(root,target):
    base=root/"src/input_common"
    paths=[base/"main.cpp",base/"CMakeLists.txt",base/"input_engine.h"]+[base/"drivers"/f for f in FILES]
    if any(not p.resolve().is_relative_to(root.resolve()) or p.is_symlink() for p in paths):
        raise ValueError("Choose a source checkout with ordinary input files.")
    main,build,engine=[p.read_text(encoding="utf-8") for p in paths[:3]]
    if "ucl_direct" in main+build or any(p.exists() for p in paths[3:]):
        raise ValueError("Existing Direct files found. Use the original diff to remove them first.")
    result=[]
    def diff(path,before,after):
        name=path.relative_to(root).as_posix()
        result.extend(difflib.unified_diff(before.splitlines(True),after.splitlines(True),
                      "a/"+name if before else "/dev/null","b/"+name))
    diff(paths[0],main,register(main))
    diff(paths[1],build,cmake(build,target,"import common;" in engine))
    for path in paths[3:]:
        diff(path,"",(HERE/path.name).read_text(encoding="utf-8"))
    return "".join(result).encode()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("emulator",choices=PORTS)
    parser.add_argument("source",type=Path)
    parser.add_argument("--save",type=Path,help="Write a new .patch file outside the source checkout")
    args=parser.parse_args()
    root=args.source.resolve()
    patch=generate(root,args.emulator)
    subprocess.run(["git","apply","--check","-"],input=patch,cwd=root,check=True)
    if args.save:
        if args.save.suffix!=".patch" or args.save.resolve().is_relative_to(root):
            parser.error("Use a new .patch path outside the emulator tree")
        with args.save.open("xb") as f:
            f.write(patch)
    print("Source check passed. No emulator files modified.")


if __name__=="__main__":
    main()
