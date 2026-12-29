"""Run the host size tool: ``python -m tools.host_size measure|report ...`` (issue #1471)."""

import sys

from tools.host_size import main

sys.exit(main())
