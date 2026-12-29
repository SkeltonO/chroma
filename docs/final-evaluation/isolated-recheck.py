from pathlib import Path
import tempfile,subprocess,hashlib,os,shutil,json
v=Path('build/qa7/v110').resolve(); z=next((v/'local').glob('*.zip')); loader=Path('build/ofx/test_load').resolve()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(z)=='ce228d6ca24ac4dc201f01412193f61701b3e477ee625e1d4eec6b6f7e1a5820'
result={'archive':sha(z)}
with tempfile.TemporaryDirectory() as d:
 home=Path(d); root=home/'Library/OFX/Plugins';root.mkdir(parents=True)
 b=root/'FilmLab.ofx.bundle'; old=v/'original.bundle'; binary='Contents/MacOS/FilmLab.ofx'
 env=dict(HOME=d,PATH='/usr/bin:/bin',TMPDIR=d,OFX_PLUGIN_PATH=str(root))
 def run(*cmd):return subprocess.check_output(cmd,env=env,cwd=d,text=True)
 run('ditto','-x','-k',z,home/'extract')
 def install(src):shutil.copytree(src,b)
 def check(stage,ref):
  run('codesign','--verify','--strict',b)
  output=run(loader,b/binary)
  assert 'plugins: 9' in output and output.strip().endswith('OK'),output
  assert sha(b/binary)==sha(ref/binary)
  result[stage]=dict(sha256=sha(b/binary),codesign=0,loader=output)
 new=home/'extract'/b.name
 install(new);check('fresh',v/b.name);b.rename(home/'fresh')
 install(old);check('previous',old);b.rename(home/'backup')
 install(new);check('upgrade',v/b.name);b.rename(home/'upgraded')
 (home/'backup').rename(b);check('rollback',old)
Path('build/v110/isolated-recheck.json').write_text(json.dumps(result,indent=2))
print([(k,x['sha256'][:12]) for k,x in result.items() if isinstance(x,dict)])
