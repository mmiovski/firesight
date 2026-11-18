from pathlib import Path
import hashlib,json,subprocess
release=Path('/u/mmiovski/firesight/.cache/training_releases/18ff39b35d90afa620e2e68b40da1ec9bba6c8b8')
expected=json.loads(Path('/projects/bidb/mmiovski/firesight/manifests/training/two_split_frozen_v1/code_sha256.json').read_text())
if subprocess.check_output(['git','rev-parse','HEAD'],cwd=release,text=True).strip()!='18ff39b35d90afa620e2e68b40da1ec9bba6c8b8':raise ValueError('Pinned commit changed')
for name,digest in expected.items():
 if hashlib.sha256((release/name).read_bytes()).hexdigest()!=digest:raise ValueError('Pinned source changed: '+name)
print('Pinned FireSight commit:','18ff39b35d90afa620e2e68b40da1ec9bba6c8b8',flush=True)
