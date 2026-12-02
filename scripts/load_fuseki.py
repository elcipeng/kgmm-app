# upload ontologi dan semua file data ke fuseki (mode fuseki)
import os
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parents[1]
url = os.getenv("FUSEKI_URL", "http://localhost:3030/kgmm")
auth = ("admin", os.getenv("FUSEKI_ADMIN_PASSWORD", "admin"))

files = [ROOT / "ontology" / "ontology.ttl", *sorted((ROOT / "data").glob("*.ttl"))]
# kosongkan default graph dulu biar tidak dobel
httpx.post(f"{url}/update", data={"update": "CLEAR DEFAULT"}, auth=auth).raise_for_status()
for f in files:
    r = httpx.post(f"{url}/data", content=f.read_bytes(), headers={"Content-Type": "text/turtle"}, auth=auth)
    r.raise_for_status()
    print("loaded", f.name)
