#!/usr/bin/env bash
set -euo pipefail
test "${GITHUB_ACTIONS:-}" = true || exit 1
export CONFIG=$(mktemp -d)
export LIBRARY=$(mktemp -d)
mkdir -p "$CONFIG/books/Atlas"
uv run python - <<'PY'
from PIL import Image
from zipfile import ZipFile
from io import BytesIO
from pathlib import Path
import os
b=BytesIO()
Image.new('RGB',(480,720),'navy').save(b,'PNG')
with ZipFile(Path(os.environ["CONFIG"])/"books/Atlas/Atlas c01.cbz","w") as z:
    z.writestr("01.png",b.getvalue())
PY
id=$(docker run --rm -d -p 127.0.0.1::25600 -v "$CONFIG/books:/data:ro" gotson/komga:1.x)
trap 'docker stop "$id"' EXIT
export KOMGA_URL="http://$(docker port "$id" 25600/tcp)"
export KOMGA_USER=reader@example.org
openssl rand -hex 20 > "$CONFIG/komga.secret"
uv run python - <<'PY'
import os,time
from pathlib import Path
import httpx
import db,komga,books
from providers import catalog
db.migrate()
user=os.environ["KOMGA_USER"]
password=(db.config/"komga.secret").read_text().strip()
c=httpx.Client(base_url=os.environ["KOMGA_URL"],timeout=20)
for _ in range(120):
    try:
        if c.get('/api/v1/claim').is_success:break
    except httpx.HTTPError:pass
    time.sleep(1)
else:raise RuntimeError('Komga startup failed')
c.post('/api/v1/claim',headers={'X-Komga-Email':user,'X-Komga-Password':password}).raise_for_status()
c.post('/api/v1/libraries',auth=(user,password),json={'name':'Manga','root':'/data'}).raise_for_status()
for _ in range(90):
    entries=komga.books(0)['books']
    if entries and entries[0]['format']:break
    time.sleep(1)
else:raise RuntimeError(str(entries))
item=entries[0]
print(item)
print(komga.acquire(item['id'],'Atlas','FR - Komga'))
key=catalog()['chapters'][0]['id']
assert books.read(key)==1
assert books.read(key,1).media_type=='image/png'
print('Komga import OK')
PY
