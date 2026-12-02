#!/bin/bash
# Check a finished book and put it in the library (see publish.py for details).
# Usage: bash ~/mouseion/pipeline/publish.sh CARD-ID [--check]
#   e.g. bash ~/mouseion/pipeline/publish.sh mendes-iliad --check
exec ~/venvs/mouseion/bin/python "$(dirname "$0")/publish.py" "$@"
