#!/usr/bin/env python3
import subprocess
import os

# Run test_pixel and capture all output
result = subprocess.run(['./build/test_pixel'], capture_output=True, text=True, cwd='/Users/osamazassir/PROJECTS/Plugins/filmlab')
print('stdout:')
print(result.stdout)
print('stderr:')
print(result.stderr)
print('returncode:', result.returncode)