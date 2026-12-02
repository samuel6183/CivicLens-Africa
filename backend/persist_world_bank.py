"""Persist only validated World Bank data; do not reset original acquisition timestamps."""
import json,sys
from pathlib import Path
from datetime import datetime,timezone
from backend.world_bank import retain_previous
from backend.economic_snapshot import INDICATORS
def main(snapshot,backup):
    d=json.loads(snapshot.read_text())
    old=json.loads(backup.read_text()) if backup.exists() else {}
    now=datetime.now(timezone.utc)
    for k in INDICATORS:
        item=d.get(k,{})
        if retain_previous(item,k,now):
            old[k]={a:b for a,b in item.items() if a not in ("cache_status","checked_at","acquisition_errors","backup_origin")}
    backup.write_text(json.dumps(old,sort_keys=True,indent=2,allow_nan=False))
if __name__=="__main__":main(Path(sys.argv[1]),Path(sys.argv[2]))
