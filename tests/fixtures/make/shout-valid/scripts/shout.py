import json
import sys

payload = json.load(sys.stdin)
json.dump({"loud": payload["state"]["name"].upper()}, sys.stdout)
