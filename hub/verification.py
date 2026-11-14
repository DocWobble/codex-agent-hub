"""Versioned, non-executing shell verification classifier.

Recognize literal command positions. Never inspect source-code/string/heredoc
contents as shell commands. An enclosing script's exit is not a suite result.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'vendor'))
import bashlex

VERSION=2
TOOLS={'exec','exec_command','shell','shell_command','functions.exec_command'}
HINT=re.compile(r'test|unittest|jest|mocha|rspec|build|lint|typecheck|compileall|mypy|pyright|ruff|flake8|clippy|tsc|make|ninja',re.I)

def literal_argv_kind(argv):
    """Known invocation semantics only; file names and arbitrary script bodies mean nothing."""
    if not argv:return None
    argv=list(argv);exe=Path(argv[0]).name
    # Transparent wrappers with an explicit executable boundary.
    if exe=='codex-output' and len(argv)>2 and argv[1]=='run' and '--' in argv:
        return literal_argv_kind(argv[argv.index('--')+1:])
    if exe=='env':
        i=1
        while i<len(argv) and (re.match(r'^\w+=',argv[i]) or argv[i] in ('--','-i','--ignore-environment')):i+=1
        return literal_argv_kind(argv[i:])
    if exe in ('uv','poetry','pipenv') and len(argv)>2 and argv[1]=='run':
        rest=argv[2:]
        if rest and rest[0]=='--':rest=rest[1:]
        return literal_argv_kind(rest) if rest and not rest[0].startswith('-') else None
    if exe=='timeout':
        rest=argv[1:]
        if rest and not rest[0].startswith('-'):return literal_argv_kind(rest[1:])
        return None
    if exe in ('command','exec'):
        return literal_argv_kind(argv[1:]) if len(argv)>1 and not argv[1].startswith('-') else None
    args=argv[1:]
    if any(x in args for x in ('--help','--version','-h','--collect-only','--collectonly','--fixtures','--fixtures-per-test','--markers','--setup-plan')):return None
    if exe in ('pytest','py.test','jest','mocha','rspec','ctest'):
        if exe=='ctest' and any(a in ('-N','--show-only') or a.startswith('--show-only=') for a in args):return None
        return 'test'
    if exe=='vitest':return None if args and args[0] in ('list','related','bench') else 'test'
    if re.fullmatch(r'python(?:\d+(?:\.\d+)*)?',exe):
        i=0
        while i<len(args):
            a=args[i]
            if a=='-m' and i+1<len(args):
                mod=args[i+1]
                if mod in ('pytest','unittest'):return 'test'
                if mod in ('compileall','mypy','pyright','ruff','flake8','build'):return 'build'
                return None
            if a in ('-c','--') or not a.startswith('-'):return None
            if a in ('-X','-W'):i+=1
            i+=1
        return None
    if exe in ('node','nodejs'):
        if any(a in ('-e','--eval','-p','--print','--test-only') for a in args):return None
        return 'test' if '--test' in args else None
    if exe in ('cargo','go','dotnet') and args:
        if args[0]=='test':return 'build' if '--no-run' in args else ('test' if '-list' not in args else None)
        if args[0] in ('build','check','clippy','vet'):return 'build'
    if exe in ('npm','pnpm','yarn','bun') and args:
        if args[0]=='test':return 'test'
        if args[0] in ('run','run-script') and len(args)>1:
            name=args[1].split(':')[0]
            if name in ('test','tests'):return 'test'
            if name in ('build','lint','typecheck','check'):return 'build'
        if exe in ('pnpm','yarn','bun') and args[0] in ('build','lint','typecheck'):return 'build'
    if exe=='npx':
        rest=[a for a in args if a not in ('--no-install','--yes','--')]
        return literal_argv_kind(rest) if rest and not rest[0].startswith('-') else None
    if exe in ('make','gmake'):
        targets=[a for a in args if not a.startswith('-') and '=' not in a]
        if any(t in ('test','tests') for t in targets):return 'test'
        if not targets or all(t in ('all','build','check','lint','typecheck') for t in targets):return 'build'
    if exe in ('cmake','ninja'):
        return 'build' if exe=='ninja' or '--build' in args else None
    if exe in ('mypy','pyright','ruff','flake8','eslint','tsc'):return 'build'
    return None

def mask_heredocs(text):
    # bashlex 0.18 does not unquote quoted heredoc delimiters. Mask all body
    # text before parsing: even unquoted body expansions are conservatively
    # left unclassified, never mined for apparent runner names.
    lines=text.splitlines(keepends=True);result=[];pending=[]
    pattern=re.compile(r"<<(-?)[ \t]*(?:'([A-Za-z_][\w]*)'|\"([A-Za-z_][\w]*)\"|([A-Za-z_][\w]*))")
    for line in lines:
        if pending:
            marker,strip_tabs=pending[0]
            check=line.rstrip('\r\n');check=check.lstrip('\t') if strip_tabs else check
            if check==marker:pending.pop(0);result.append(line)
            else:result.append(''.join('\n' if ch=='\n' else ' ' for ch in line))
            continue
        def replace(m):
            marker=m.group(2) or m.group(3) or m.group(4);pending.append((marker,bool(m.group(1))))
            prefix='<<'+m.group(1)+' '+marker
            return prefix+' '*(len(m.group())-len(prefix))
        result.append(pattern.sub(replace,line))
    if pending:raise ValueError('Incomplete heredoc')
    return ''.join(result)

def shell_invocations(command):
    """Return literal candidates and whether this is one directly scoped invocation."""
    if isinstance(command,(list,tuple)):
        argv=list(command)
        if not all(isinstance(x,str) for x in argv):return [],'unsupported'
        if argv and Path(argv[0]).name in ('bash','sh','dash','zsh'):
            if any(a in ('-n','--noexec') for a in argv[1:]):return [],'syntax_only'
            ci=next((i for i,a in enumerate(argv[1:],1) if a in ('-c','-lc','-cl','-ic','-ilc')),None)
            if ci is not None and ci+1<len(argv):return shell_invocations(argv[ci+1])
            return [],'unsupported'
        kind=literal_argv_kind(argv)
        dynamic=any('$' in a or '`' in a for a in argv)
        return ([{'kind':kind,'argv':argv,'scope':'dynamic' if dynamic else 'direct'}] if kind else []),'parsed'
    if not isinstance(command,str) or len(command)>1_000_000:return [],'unsupported'
    if not HINT.search(command):return [],'no_known_runner'
    try:
        masked=mask_heredocs(command)
        trees=bashlex.parse(masked)
    except (Exception,RecursionError):return [],'unparsed'
    found=[];nodes=0
    direct=len(trees)==1 and trees[0].kind=='command'
    def walk(node,scope):
        nonlocal nodes
        nodes+=1
        if nodes>5000:raise ValueError('AST node budget exceeded')
        if node.kind=='function':return  # Definition is not invocation.
        if node.kind=='command':
            words=[p for p in node.parts if p.kind=='word']
            argv=[p.word for p in words]
            if argv:
                dynamic=any(getattr(p,'parts',[]) for p in words)
                exe=Path(argv[0]).name
                if exe in ('bash','sh','dash','zsh'):
                    if any(a in ('-n','--noexec') for a in argv[1:]):return
                    ci=next((i for i,a in enumerate(argv[1:],1) if a in ('-c','-lc','-cl','-ic','-ilc')),None)
                    if ci is not None and ci+1<len(argv):
                        nested,status=shell_invocations(argv[ci+1])
                        for n in nested:
                            if scope!='direct':n['scope']=scope
                        found.extend(nested)
                else:
                    kind=literal_argv_kind(argv)
                    if kind:found.append({'kind':kind,'argv':argv,'scope':'dynamic' if dynamic else scope})
        for key,value in vars(node).items():
            if key in ('pos','word','kind'):continue
            if hasattr(value,'kind'):walk(value,'compound')
            elif isinstance(value,list):
                for child in value:
                    if hasattr(child,'kind'):walk(child,'compound')
    try:
        for tree in trees:walk(tree,'direct' if direct else 'compound')
    except (Exception,RecursionError):return [],'unparsed'
    return found,'parsed'

def extract_command(d):
    p=d.get('payload') or {};item=p.get('item') or {}
    if p.get('type')=='item_completed' and item.get('type')=='CommandExecution':return item.get('command'),'execution'
    if d.get('type')=='response_item' and p.get('type') in ('function_call','custom_tool_call') and p.get('name') in TOOLS:
        args=p.get('arguments') or p.get('input')
        if isinstance(args,str):
            try:args=json.loads(args)
            except (ValueError,TypeError):return None,None  # e.g. orchestrator JavaScript is not shell.
        if isinstance(args,dict):return args.get('cmd') or args.get('command'),'invocation'
    return None,None

def exit_code(output):
    if isinstance(output,str):
        try:value=json.loads(output)
        except (ValueError,TypeError):value=None
    else:value=output
    if isinstance(value,dict):
        for obj in (value,value.get('metadata')):
            if isinstance(obj,dict) and type(obj.get('exit_code')) is int:return obj['exit_code']
        return None
    if isinstance(output,str):
        # Only a terminal receipt header, never arbitrary stdout containing an exit string.
        if output.startswith('Chunk ID:'):
            boundary=re.search(r'^(?:Final output|Output):(?:\r?$)',output,re.M)
            header=output[:boundary.start()] if boundary else ''
        else:header=output if '\n' not in output else ''
        match=re.search(r'^Process exited with code (-?\d+)\s*$',header,re.M)
        if match:return int(match[1])
    return None

def analyze(d):
    command,source=extract_command(d)
    if source is None:return {'version':VERSION,'source':None,'invocations':[],'parse_status':'not_shell','action':None,'outcome':None}
    candidates,status=shell_invocations(command);direct=[x for x in candidates if x['scope']=='direct']
    categories={x['kind'] for x in candidates}
    action='command.run'
    if len(candidates)==len(direct)==1:action=direct[0]['kind']+'.run'
    elif categories:action=(next(iter(categories)) if len(categories)==1 else 'verification')+'.command'
    item=(d.get('payload') or {}).get('item') or {};code=item.get('exit_code') if source=='execution' else None
    outcome=('passed' if code==0 else 'failed') if type(code) is int and action in ('test.run','build.run') else None
    return {'version':VERSION,'source':source,'invocations':candidates,'parse_status':status,'action':action,'outcome':outcome,'exit_code':code,'reason':'Exit outcomes apply only to a single direct verification invocation; compound/dynamic scripts retain unknown suite outcomes.'}
