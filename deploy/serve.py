"""Container entry point: listen on all interfaces inside the container."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from server import Handler, Server  # noqa: E402

print("Overlap is listening on port 8000", flush=True)
Server(("0.0.0.0", 8000), Handler).serve_forever()
