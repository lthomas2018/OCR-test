import sys
from pathlib import Path

workspace_packages = Path(__file__).with_name(".python_packages")
if workspace_packages.exists():
    sys.path.insert(0, str(workspace_packages))

from src.app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
