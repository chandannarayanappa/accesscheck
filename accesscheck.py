"""Offline, static HTML accessibility triage; not a WCAG conformance verdict."""
from html.parser import HTMLParser
from dataclasses import dataclass,field
from collections import Counter
import json

VOID=set('area base br col embed hr img input link meta param source track wbr'.split())
IGNORED={'script','style','template','noscript'}
@dataclass
class Node:
    tag:str
    attrs:dict
    line:int
    parent:object=None
    children:list=field(default_factory=list)
    def hidden(self):
        return self.tag in IGNORED or 'hidden' in self.attrs or (self.attrs.get('aria-hidden') or '').lower()=='true' or (self.tag=='input' and self.attrs.get('type','').lower()=='hidden') or (self.parent is not None and self.parent.hidden())
    def words(self,include_hidden=False):
        if not include_hidden and self.hidden(): return ''
        if self.tag in IGNORED: return ''
        if self.tag=='img': return self.attrs.get('alt','')
        return ' '.join(x if isinstance(x,str) else x.words(include_hidden) for x in self.children).strip()

class Tree(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True); self.root=Node('#document',{},1); self.stack=[self.root]; self.nodes=[]
    def handle_starttag(self,tag,attrs):
        n=Node(tag,{k:(v or '') for k,v in attrs},self.getpos()[0],self.stack[-1]); self.stack[-1].children.append(n); self.nodes.append(n)
        if tag not in VOID: self.stack.append(n)
    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
        if tag not in VOID: self.handle_endtag(tag)
    def handle_endtag(self,tag):
        for i in range(len(self.stack)-1,0,-1):
            if self.stack[i].tag==tag: del self.stack[i:]; break
    def handle_data(self,data): self.stack[-1].children.append(data)

def audit(html):
    if not isinstance(html,str) or len(html)>200000: raise ValueError('HTML must be text of at most 200,000 characters')
    t=Tree(); t.feed(html); t.close(); nodes=t.nodes
    if len(nodes)>10000: raise ValueError('too many elements')
    # Limit depth for recursive visibility/text checks.
    for n in nodes:
        depth=0; p=n.parent
        while p is not None:
            depth+=1
            if depth>120: raise ValueError('HTML nesting exceeds 120 elements')
            p=p.parent
    findings=[]
    def add(rule,node,message,severity='error'):
        findings.append(dict(rule=rule,line=node.line,element=node.tag,severity=severity,message=message))
    ids={}; counts=Counter(n.attrs['id'] for n in nodes if n.attrs.get('id'))
    for n in nodes:
        if n.attrs.get('id'): ids.setdefault(n.attrs['id'],n)
    labels={}
    for n in nodes:
        if n.tag=='label' and n.attrs.get('for'): labels.setdefault(n.attrs['for'],[]).append(n)
    def explicit(n):
        refs=n.attrs.get('aria-labelledby','').split()
        value=' '.join(ids[x].words(True) for x in refs if x in ids).strip()
        return value or n.attrs.get('aria-label','').strip()
    def label_name(n):
        if explicit(n): return True
        if any(l.words() for l in labels.get(n.attrs.get('id'),[])): return True
        p=n.parent
        while p:
            if p.tag=='label' and p.words(): return True
            p=p.parent
        return bool(n.attrs.get('title','').strip())
    root=next((n for n in nodes if n.tag=='html'),None)
    if root is None or not root.attrs.get('lang','').strip(): add('document-lang',root or t.root,'Declare the document language on the html element.')
    if not any(n.tag=='title' and n.words(True).strip() for n in nodes): add('document-title',root or t.root,'Provide a descriptive page title.')
    previous=0
    for n in nodes:
        a=n.attrs
        if a.get('id') and counts[a['id']]>1: add('duplicate-id',n,f"ID '{a['id']}' is not unique.")
        if n.hidden(): continue
        if 'aria-labelledby' in a:
            missing=[x for x in a['aria-labelledby'].split() if x not in ids]
            if missing: add('broken-labelledby',n,'aria-labelledby references missing IDs: '+', '.join(missing))
        if n.tag=='img' and 'alt' not in a: add('image-alt',n,'Provide an alt attribute; use empty alt only for decorative images.')
        typ=a.get('type','text').lower()
        if n.tag in {'select','textarea'} or (n.tag=='input' and typ not in {'hidden','submit','reset','button','image'}):
            if not label_name(n): add('form-label',n,'Provide an associated label or accessible name; placeholder alone is insufficient.')
        if n.tag=='input' and typ=='image' and not (a.get('alt','').strip() or explicit(n)): add('image-input-name',n,'Provide an accessible name for the image submit control.')
        if n.tag=='input' and typ=='button' and not (a.get('value','').strip() or explicit(n) or a.get('title','').strip()): add('control-name',n,'Provide a meaningful button name.')
        if n.tag=='button' or (n.tag=='a' and 'href' in a) or a.get('role') in {'button','link'}:
            if not (explicit(n) or n.words() or a.get('title','').strip()): add('control-name',n,'Provide an accessible name for this interactive element.')
        if n.tag in {'h1','h2','h3','h4','h5','h6'}:
            level=int(n.tag[1]);
            if (previous and level>previous+1) or (not previous and level>1): add('heading-order',n,'Review skipped heading levels and document structure.','review')
            previous=level
        if n.tag=='iframe' and not (a.get('title','').strip() or explicit(n)): add('iframe-title',n,'Provide a descriptive iframe title or accessible name.')
        if n.tag=='video' and not any(isinstance(c,Node) and c.tag=='track' and c.attrs.get('kind','').lower()=='captions' for c in n.children): add('video-captions',n,'Review whether synchronized captions are needed. Static HTML cannot establish media content.','review')
    findings.sort(key=lambda x:(x['line'],x['rule'],x['element']))
    return dict(summary=dict(errors=sum(f['severity']=='error' for f in findings),review=sum(f['severity']=='review' for f in findings),elements=len(nodes)),findings=findings,limitations='Static source triage only: does not evaluate rendered CSS, JavaScript, keyboard behavior, contrast, or complete accessible-name computation. Manual review required.')

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('input'); p.add_argument('--fail-on-errors',action='store_true'); args=p.parse_args()
    try:
        with open(args.input,encoding='utf8') as f: result=audit(f.read())
        print(json.dumps(result,indent=2)); raise SystemExit(1 if args.fail_on_errors and result['summary']['errors'] else 0)
    except (ValueError,OSError) as exc: p.exit(2,f'Error: {exc}\n')
