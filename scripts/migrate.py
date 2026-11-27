"""Add the community tables without destroying existing accounts or projects."""
import os, sys, sqlite3
from pathlib import Path
from datetime import datetime
root=Path(__file__).resolve().parents[1]
os.chdir(root)
url=os.getenv('DATABASE_URL','sqlite:///./relaygraph.db')
if url.startswith('sqlite:///'):
    source=Path(url.removeprefix('sqlite:///'))
    if source.exists():
        target=root/'.data'/'backups'/('relaygraph-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'.db')
        target.parent.mkdir(parents=True,exist_ok=True)
        with sqlite3.connect(source) as src, sqlite3.connect(target) as dest:src.backup(dest)
        print('Existing SQLite data backed up in .data/backups/.')
sys.path.insert(0,str(root/'services/api'))
from app.db import Base,engine
Base.metadata.create_all(engine)
print('Community profile, inbox, and contribution tables are ready. Existing project records are preserved.')
