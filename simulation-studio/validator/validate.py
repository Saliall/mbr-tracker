#!/usr/bin/env python3
"""Offline launcher. No installation, network, pip, Android SDK, or compilation needed."""
import os
import pathlib
import shutil
import sys
import subprocess
import tempfile
root = pathlib.Path(__file__).resolve().parent
jar = root / "scenario-validator.jar"
if not jar.is_file():
    jar = root / "build" / "scenario-validator.jar"
java = os.environ.get("JAVA") or shutil.which("java")
if not java:
    print("Java runtime not found. Requires Java 8+ (e.g. existing OpenJDK JRE). "
          "If your Linux environment contains no Java, use an offline Java runtime "
          "with JAVA=/path/to/bin/java; no downloads are performed.", file=sys.stderr)
    sys.exit(2)
if not jar.is_file():
    print("Missing scenario-validator.jar; unpack the complete kit.", file=sys.stderr)
    sys.exit(2)
command = [java, "-Djava.awt.headless=true", "-Xmx512m", "-jar", str(jar), *sys.argv[1:]]
if "--frames" in sys.argv and not os.environ.get("XDG_CACHE_HOME"):
    with tempfile.TemporaryDirectory(prefix="simulation-font-cache-") as cache:
        env = dict(os.environ, XDG_CACHE_HOME=cache)
        sys.exit(subprocess.call(command, env=env))
sys.exit(subprocess.call(command))
