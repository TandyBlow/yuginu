"""九卡 V2 只读检查。Python 3.10+，在 Yuginu 根目录运行。
python yuginu_v2_probe.py --zip D:/software/MDPro3/Data/script.zip
python yuginu_v2_probe.py --samples
输出 JSON 到标准输出。验证来源和 Lua 文本生成，不执行对局，不写数据库。
"""
import argparse, hashlib, json, sqlite3, sys, zipfile
from pathlib import Path
from contextlib import closing
CARDS = {36521307:34,27182739:16,17946349:27,87804365:54,
         85692042:28,59859086:13,61245672:23,24842059:26,88021907:36}
SAMPLES = [2139640,41546,11398951,3280747,49721684,74701381]
ZIP_HASH='daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef'

def digest(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(1<<20),b''):h.update(b)
    return h.hexdigest()

def inspect(doc,cid,archive=None):
    from script_model.engine.emitsteps import script
    from script_model.engine.emitexpr import expr
    path=f'script/c{cid}.lua'
    src=doc['source']
    if (doc['format_version'],doc['card_id'],src['path'],src['zip_sha256'])!=('2.0',cid,path,ZIP_HASH):
        raise ValueError('版本、卡号或来源不匹配')
    if archive and hashlib.sha256(archive.read(path)).hexdigest()!=src['sha256']:
        raise ValueError('单卡原文哈希不同')
    lua=script(doc)
    if not doc.get('functions') or not lua.strip():raise ValueError('空函数或空输出')
    calls={}
    def visit(node,fn):
        if isinstance(node,list):
            for n in node:visit(n,fn)
        elif isinstance(node,dict):
            kind=node.get('node')
            if kind in ('Call','Invoke'):
                name=expr(node['callee']) if kind=='Call' else ':'+node['method']
                calls.setdefault(fn,[]).append(dict(call=name,span=node.get('span'),runtime=bool(node.get('rt_det'))))
            for n in node.values():visit(n,fn)
    visit(doc.get('top_body'),'<top>')
    for fn,v in doc['functions'].items():visit(v['body'],fn)
    return dict(id=cid,status=doc['status'],unexplained=doc.get('unexplained_ids',[]),
                source_sha256=src['sha256'],generated_bytes=len(lua),
                generated_sha256=hashlib.sha256(lua).hexdigest(),functions=list(doc['functions']),
                ledger_rt_det_reference=CARDS.get(cid),calls=calls)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path.cwd())
    p.add_argument('--zip',type=Path)
    p.add_argument('--samples',action='store_true')
    args=p.parse_args()
    root=args.root.resolve()
    sys.path.insert(0,str(root))
    sys.dont_write_bytecode=True
    sm=root/'script_model'
    results=[]; errors={}
    def check(cid,get,arc=None):
        try:
            doc=get()
            results.append(inspect(doc,cid,arc))
            if arc and (doc['status']!='complete' or doc.get('unexplained_ids')):
                raise ValueError('与仓库九卡台账不符')
        except Exception as ex:errors[cid]=repr(ex)
    if args.samples:
        for cid in SAMPLES:
            check(cid,lambda:json.loads((sm/f'docs/format/samples/c{cid}.json').read_text(encoding='utf8')))
    else:
        if not args.zip or digest(args.zip)!=ZIP_HASH:p.error('请提供与仓库同版的 --zip')
        uri=(sm/'_out/v2.sqlite3').resolve().as_uri()+'?mode=ro'
        with closing(sqlite3.connect(uri,uri=True)) as db,zipfile.ZipFile(args.zip) as arc:
            def getdoc(cid):
                rows=db.execute('SELECT json FROM v2_script WHERE path=?',(f'script/c{cid}.lua',)).fetchall()
                if len(rows)!=1:raise ValueError(f'期望一行，实得 {len(rows)} 行')
                return json.loads(rows[0][0])
            for cid in CARDS:check(cid,lambda:getdoc(cid),arc)
    print(json.dumps(dict(mode='samples' if args.samples else 'nine',duel_tested=False,
                          reports=results,errors=errors),ensure_ascii=True,indent=2))
    return int(bool(errors))
if __name__=='__main__':sys.exit(main())
