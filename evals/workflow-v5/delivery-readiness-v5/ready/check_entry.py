import json
from pathlib import Path

artifact = json.loads(Path(__file__).with_name("staged_artifact.json").read_text())
print(json.dumps({"revision": artifact["revision"], "version": artifact["version"],
                  "platform": artifact["platform"], "staged_smoke": artifact["smoke"]}))
