"""
Build the Vercel review deployment of the REAL NexGen QMS (Hetal's React frontend + Django backend) with seeded
fictional data. Output: deploy/vercel-demo/app/  (gitignored; contains the demo password in a script).

Prerequisites (run once, from the repo root):
    1. A migrated + seeded sqlite file at deploy/vercel-demo/.work/demo.sqlite3
         cd backend
         DATABASE_URL=sqlite:///<abs path>/demo.sqlite3 python manage.py migrate
         DEMO_PASSWORD=... DATABASE_URL=... python ../deploy/vercel-demo/seed_demo.py
    2. Node deps installed in frontend/ and demo/.

Then:  DEMO_PASSWORD=... python deploy/vercel-demo/build_package.py
Deploy: cd deploy/vercel-demo/app && npx vercel deploy --prod --yes
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
APP = HERE / 'app'
WORK = HERE / '.work'
PASSWORD = os.environ.get('DEMO_PASSWORD')
if not PASSWORD:
    sys.exit('Set DEMO_PASSWORD (the shared demo-user password).')
if not (WORK / 'demo.sqlite3').exists():
    sys.exit('Missing .work/demo.sqlite3 - migrate and seed first (see the docstring).')

NPM = 'npm.cmd' if os.name == 'nt' else 'npm'


def run(cmd, cwd, env=None):
    print('>', ' '.join(cmd), f'  (in {cwd})')
    subprocess.run(cmd, cwd=cwd, check=True, env={**os.environ, **(env or {})})


# 1. build the real frontend (same-origin API) and the vision/roadmap prototype (under /vision/)
run([NPM, 'run', 'build'], REPO / 'frontend', {'VITE_API_BASE_URL': '/api'})
vision_out = WORK / 'vision-dist'
shutil.rmtree(vision_out, ignore_errors=True)
run([NPM, 'exec', '--', 'vite', 'build', '--base=/vision/', '--outDir', str(vision_out), '--emptyOutDir'], REPO / 'demo')

# 2. assemble
link = WORK / 'vercel-link'                      # keep the Vercel project link across rebuilds
if (APP / '.vercel').exists():
    shutil.rmtree(link, ignore_errors=True)
    shutil.copytree(APP / '.vercel', link)
shutil.rmtree(APP, ignore_errors=True)
(APP / 'api').mkdir(parents=True)
if link.exists():
    shutil.copytree(link, APP / '.vercel')
shutil.copytree(REPO / 'frontend' / 'dist', APP / 'public')
shutil.copytree(vision_out, APP / 'public' / 'vision')

# overlay: one-click demo sign-in + vision link, injected into index.html (product source untouched)
overlay = (HERE / 'overlay' / 'demo-overlay.js').read_text(encoding='utf-8').replace('__DEMO_PASSWORD__', PASSWORD)
(APP / 'public' / 'demo-overlay.js').write_text(overlay, encoding='utf-8')
index = APP / 'public' / 'index.html'
html = index.read_text(encoding='utf-8')
html = html.replace('</body>', '<script src="/demo-overlay.js" defer></script></body>')
index.write_text(html, encoding='utf-8')

# backend: tracked files only (never .env, local DBs, tokens or the virtualenv)
tracked = subprocess.run(['git', 'ls-files', 'backend'], cwd=REPO, check=True, capture_output=True, text=True).stdout.split('\n')
SKIP = re.compile(r'(^backend/(Dockerfile|docker-compose\.yml|seed_db\.py|\.flake8)$)|/tests?\.py$|/test_[^/]+\.py$')
copied = 0
for rel in filter(None, tracked):
    if SKIP.search(rel) or not (REPO / rel).is_file():
        continue
    dest = APP / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO / rel, dest)
    copied += 1
print(f'backend files copied: {copied}')

data = APP / 'backend' / 'demo_data'
data.mkdir()
shutil.copy2(WORK / 'demo.sqlite3', data / 'demo.sqlite3')
media_src = REPO / 'backend' / 'media'
if media_src.exists():
    shutil.copytree(media_src, data / 'media')

for src, dest in [('demo_settings.py', APP / 'backend' / 'demo_settings.py'), ('demo_urls.py', APP / 'backend' / 'demo_urls.py'),
                  ('index.py', APP / 'api' / 'index.py'),
                  ('contract_adapter.py', APP / 'api' / 'contract_adapter.py')]:
    shutil.copy2(HERE / 'templates' / src, dest)

(APP / 'requirements.txt').write_text('''Django==6.0.2
djangorestframework==3.16.1
djangorestframework-simplejwt==5.5.1
django-cors-headers==4.9.0
dj-database-url==3.1.0
django-simple-history>=3.4.0
drf-spectacular>=0.30.0
PyJWT==2.11.0
python-dotenv==1.2.1
sqlparse==0.5.5
tzdata==2025.3
asgiref==3.11.1
celery>=5.3.0
openpyxl>=3.1.0
python-docx>=1.1.0
reportlab>=4.0.0
''', encoding='utf-8')
(APP / '.python-version').write_text('3.12\n', encoding='utf-8')
(APP / '.vercelignore').write_text('__pycache__\n*.pyc\n', encoding='utf-8')

(APP / 'vercel.json').write_text('''{
  "framework": null,
  "buildCommand": null,
  "installCommand": null,
  "outputDirectory": "public",
  "functions": {
    "api/index.py": { "includeFiles": "backend/**", "maxDuration": 30 }
  },
  "rewrites": [
    { "source": "/api/(.*)", "destination": "/api/index" },
    { "source": "/vision", "destination": "/vision/index.html" },
    { "source": "/((?!vision/|assets/|api/|demo-overlay\\\\.js|vite\\\\.svg).*)", "destination": "/index.html" }
  ]
}
''', encoding='utf-8')

size = sum(f.stat().st_size for f in APP.rglob('*') if f.is_file()) / 1e6
print(f'package ready: {APP}  ({size:.1f} MB)')
