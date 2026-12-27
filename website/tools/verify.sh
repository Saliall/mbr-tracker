#!/usr/bin/env bash
# Run from website/ on a machine with Node and Python 3.
set -euo pipefail
for file in dist/*.js; do node --check "$file"; done
node checks/core.cjs
node checks/bundle.cjs
