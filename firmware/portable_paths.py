"""Avoid embedding the build computer's home directory in assertion strings."""
from pathlib import Path

Import("env")
for key, label in (("PROJECT_PACKAGES_DIR", "packages"), ("PROJECT_DIR", "firmware")):
    folder = Path(env.subst("$" + key)).resolve()
    for path in {str(folder), folder.as_posix()}:
        env.Append(CCFLAGS=["-ffile-prefix-map=" + path + "=" + label])
