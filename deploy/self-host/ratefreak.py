#!/usr/bin/env python3
"""Explicit lifecycle commands for one private RateFreak instance."""
import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys
# Downloaded online packages have an exact, immutable file inventory.
sys.dont_write_bytecode = True
from urllib.parse import urlsplit

class OperatorError(Exception):
    pass

SECRET_NAMES = ('ingress', 'proxy', 'setup', 'postgres', 'migrator', 'runtime')
PACKAGE = Path(__file__).resolve().parent

def safe_path(path):
    path = Path(os.path.abspath(path))
    if any(c in str(path) for c in '\n\r\0'):
        raise OperatorError('Instance paths must not contain control characters.')
    for parent in [path, *path.parents]:
        if parent.is_symlink(): raise OperatorError('Symbolic links are not allowed in instance paths.')
    return path

def private_directory(path):
    path=safe_path(path)
    if not path.exists(): path.mkdir(mode=0o700, parents=True)
    if not path.is_dir() or stat.S_IMODE(path.stat().st_mode)!=0o700 or path.stat().st_uid != os.getuid():
        raise OperatorError('Instance configuration directories must be owned by the operator and mode 0700.')
    return path

def sync_directory(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)

def exclusive_file(path, data):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,'wb') as stream:
            stream.write(data);stream.flush();os.fsync(stream.fileno())
    finally:sync_directory(path.parent)

def read_private(path):
    safe_path(path)
    if not path.is_file() or stat.S_IMODE(path.stat().st_mode)!=0o600 or path.stat().st_uid!=os.getuid():
        raise OperatorError('Configuration files must be operator-owned regular files with mode 0600.')
    return path.read_bytes()

def origin_value(origin):
    if any(c.isspace() or ord(c)<32 for c in origin): raise OperatorError('Use one HTTPS root origin.')
    value=urlsplit(origin)
    try:port=value.port
    except ValueError:raise OperatorError('Invalid origin port.') from None
    if value.scheme!='https' or not value.hostname or value.username or value.password or value.path not in ('','/') or value.query or value.fragment:
        raise OperatorError('Use one HTTPS root origin without credentials, path or query.')
    # Hostname is also used in edge configuration; exclude configuration metacharacters.
    if not re.fullmatch(r'[a-zA-Z0-9.-]+',value.hostname):raise OperatorError('Use a DNS hostname for the reference installation.')
    return 'https://'+value.hostname.lower()+(f':{port}' if port else '')

def initialize(root, origin, local_tls, repair_missing=True):
    origin=origin_value(origin)
    root=private_directory(root)
    config={'origin':origin,'localTls':bool(local_tls),'format':1}
    config_path=root/'instance.json'
    if config_path.exists() or config_path.is_symlink():
        try:existing=json.loads(read_private(config_path))
        except (ValueError,UnicodeError):raise OperatorError('Invalid existing instance configuration.') from None
        if existing!=config:raise OperatorError('Existing configuration differs; refusing implicit reconfiguration.')
    if not repair_missing and (not (root/'secrets').is_dir() or any(not (root/'secrets'/name).exists() for name in SECRET_NAMES)):
        raise OperatorError('Missing credentials; normal lifecycle commands never generate replacement secrets. Review explicit initialization.')
    directory=private_directory(root/'secrets')
    previous=[]
    for name in SECRET_NAMES:
        path=directory/name
        if path.exists() or path.is_symlink():
            value=read_private(path).decode('ascii').strip()
            if not re.fullmatch('[a-f0-9]{64}',value):raise OperatorError('Existing secret is invalid; refusing automatic replacement.')
            previous.append(value)
    if len(previous)!=len(set(previous)):raise OperatorError('Secrets must be independent.')
    # Validate everything before repairing missing outputs. Never replace existing credentials.
    if not config_path.exists():exclusive_file(config_path,(json.dumps(config,indent=2)+'\n').encode())
    for name in SECRET_NAMES:
        path=directory/name
        if not path.exists():exclusive_file(path,(secrets.token_hex(32)+'\n').encode())
    return config

def load_instance(root):
    root=safe_path(root)
    try:config=json.loads(read_private(root/'instance.json'))
    except (OSError,ValueError):raise OperatorError('Initialize the instance before running this command.') from None
    initialize(root,config['origin'],config['localTls'],repair_missing=False)
    return root,config

def compose(root, config, ingress=None):
    env=os.environ.copy()
    env['RATEFREAK_INSTANCE_DIR']=str(root)
    env['RATEFREAK_PUBLIC_ORIGIN']=config['origin']
    env['RATEFREAK_HOSTNAME']=urlsplit(config['origin']).hostname
    policy=root/'journal-policy.json'
    enabled=policy.exists() and json.loads(read_private(policy)).get('independentReplicationConfirmed') is True
    env['RATEFREAK_API_ERASURE_JOURNAL_PATH']='/journal/account-erasures.jsonl' if enabled else ''
    selection=selected_images(root)
    references=selected_reference_images(root)
    for name,tag in {**selection,**references}.items():env['RATEFREAK_'+name.upper()+'_IMAGE']=tag
    project='ratefreak-'+hashlib.sha256(str(root).encode()).hexdigest()[:12]
    command=['docker','compose','--project-name',project,'-f',str(PACKAGE/'compose.yaml')]
    if ingress:command+=['-f',str(PACKAGE/('compose.caddy.yaml' if ingress=='caddy' else 'compose.host-proxy.yaml'))]
    override=root/'compose.override.yaml'
    if override.exists() or override.is_symlink():
        read_private(override)
        command+=['-f',str(override)]
    if (root/'release-selection.json').exists() and (references or all(value.startswith('sha256:') for value in selection.values())):
        resolved=json.loads(execute(command+['--profile','*','config','--format','json'],env,capture=True))
        expected={service:selection[kind] for service,kind in {'api':'api','web':'web','tools':'tools','migrate':'tools','storage-init':'tools'}.items()}
        expected.update({name:image for name,image in references.items() if name=='postgres' or ingress=='caddy' or name in resolved.get('services',{})})
        for service,image in expected.items():
            if resolved.get('services',{}).get(service,{}).get('image')!=image:
                raise OperatorError('Instance overrides must not replace individual images in a selected release.')
    return command,env

def execute(command,env=None,capture=False):
    try:
        result=subprocess.run(command,env=env,check=True,text=True,stdout=subprocess.PIPE if capture else None)
        return result.stdout if capture else None
    except subprocess.CalledProcessError:raise OperatorError('Command failed. Keep application writers stopped and inspect sanitized service diagnostics.') from None

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--instance-dir',required=True,type=Path)
    sub=parser.add_subparsers(dest='command',required=True)
    init=sub.add_parser('init');init.add_argument('--origin',required=True);init.add_argument('--local-tls',action='store_true')
    for name in ['build','prepare','migrate','start','stop','status']:
        action=sub.add_parser(name)
        if name=='start':action.add_argument('--ingress',choices=['caddy','external'],default='caddy')
    for name in ['load-release','pull-release']:
        release=sub.add_parser(name);release.add_argument('--bundle',required=True,type=Path)
    deletion=sub.add_parser('enable-deletion');deletion.add_argument('--confirm-independent-journal',required=True,action='store_true')
    backup=sub.add_parser('backup');backup.add_argument('--output',required=True,type=Path)
    restore=sub.add_parser('restore');restore.add_argument('--backup',required=True,type=Path);restore.add_argument('--journal',required=True,type=Path);restore.add_argument('--tmdb-policy',required=True,type=Path);restore.add_argument('--igdb-policy',required=True,type=Path);restore.add_argument('--confirm-restore',action='store_true',required=True)
    replay=sub.add_parser('replay');replay.add_argument('--database-name',required=True);replay.add_argument('--confirm-erasure-replay',action='store_true',required=True)
    remove = sub.add_parser('tmdb-remove')
    remove.add_argument('--database-name', required=True)
    choice = remove.add_mutually_exclusive_group(required=True)
    choice.add_argument('--identity')
    choice.add_argument('--terminate', action='store_true')
    remove.add_argument('--poster', action='append', default=[], help='Additional known poster filename for the blocked identity; repeat as needed.')
    remove.add_argument('--confirm-tmdb-removal', action='store_true', required=True)
    remove = sub.add_parser('igdb-remove')
    remove.add_argument('--database-name', required=True)
    choice = remove.add_mutually_exclusive_group(required=True)
    choice.add_argument('--identity')
    choice.add_argument('--terminate', action='store_true')
    remove.add_argument('--poster', action='append', default=[], help='Additional known poster filename for the blocked identity; repeat as needed.')
    remove.add_argument('--confirm-igdb-removal', action='store_true', required=True)
    args=parser.parse_args()
    try:
        if args.command=='init':
            root=private_directory(args.instance_dir)
            with instance_lock(root):initialize(root,args.origin,args.local_tls)
            print('Private instance configuration initialized; existing credentials preserved.')
            return 0
        root=safe_path(args.instance_dir)
        with instance_lock(root):
            root,config=load_instance(root)
            # Online metadata must validate before even Docker/Compose inspection.
            command,env=(None,None) if args.command=='pull-release' else compose(root,config,getattr(args,'ingress',None))
            dispatch(args,root,config,command,env)
        return 0
    except (OperatorError,OSError,UnicodeError,ValueError,KeyError) as error:
        print(str(error) if isinstance(error,OperatorError) else 'Operation failed; check protected instance paths and configuration.',file=sys.stderr)
        return 1

def write_state(path, value):
    safe_path(path)
    if path.exists():read_private(path)
    temporary=path.with_name(path.name+'.'+secrets.token_hex(8)+'.tmp')
    exclusive_file(temporary,(json.dumps(value,indent=2)+'\n').encode())
    os.replace(temporary,path);sync_directory(path.parent)

def require_ready(root, allow_tmdb_pending=False, allow_igdb_pending=False):
    if (root/'restore-pending').exists():raise OperatorError('Restore replay and verification must finish before starting writers.')
    tmdb_pending = root / 'tmdb-removal-pending.json'
    if not allow_tmdb_pending and (tmdb_pending.exists() or tmdb_pending.is_symlink()):
        raise OperatorError('Finish the pending TMDB removal before starting writers.')
    igdb_pending = root / 'igdb-removal-pending.json'
    if not allow_igdb_pending and (igdb_pending.exists() or igdb_pending.is_symlink()):
        raise OperatorError('Finish the pending IGDB removal before starting writers.')
    if not (root/'migrated.json').exists():raise OperatorError('Run explicit prepare and migrate before starting applications.')
    try:return json.loads(read_private(root/'migrated.json'))
    except ValueError:raise OperatorError('Invalid migration acceptance record.') from None

def override_signature(root):
    path=root/'compose.override.yaml'
    return hashlib.sha256(read_private(path)).hexdigest() if path.exists() else ''

@contextmanager
def instance_lock(root):
    path=safe_path(root/'maintenance.lock')
    if path.exists():read_private(path)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_NOFOLLOW,0o600)
    try:
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise OperatorError('Another instance lifecycle operation is active.') from None
        yield
    finally:os.close(fd)

def activate_selection(root,selection):
    write_state(root/'release-selection.json',selection)
    if (root/'migrated.json').exists():(root/'migrated.json').unlink()
    sync_directory(root)

def select_source(root):
    images=release_images()
    names=['postgres','caddy']
    values=execute(['docker','image','inspect','--format','{{.Id}}',*['ratefreak-'+name+':local' for name in names]],capture=True).splitlines()
    if len(values)!=2 or not all(re.fullmatch(r'sha256:[a-f0-9]{64}',value) for value in values):raise OperatorError('Missing or invalid reference image identities.')
    references={name:{'id':image,'tag':'ratefreak-'+name+':local'} for name,image in zip(names,values)}
    activate_selection(root,{'format':1,'mode':'source','images':{name:{'id':image,'tag':'ratefreak-'+name+':local'} for name,image in images.items()},'reference_images':references})


def selected_images(root):
    path=root/'release-selection.json'
    if not path.exists():return {name:'ratefreak-'+name+':local' for name in ['api','web','tools']}
    from release_bundle import read_manifest
    read_private(path)
    selection=read_manifest(path)
    if set(selection.get('images',{}))!={'api','web','tools'}:raise OperatorError('Invalid selected release.')
    result={}
    for name,image in selection['images'].items():
        tag=image.get('tag','')
        if not re.fullmatch('ratefreak-'+name+r':[0-9A-Za-z._-]+',tag):raise OperatorError('Invalid selected image tag.')
        image_id=image.get('id','')
        if selection.get('mode')=='source' and 'reference_images' not in selection:result[name]=tag
        elif re.fullmatch('sha256:[a-f0-9]{64}',image_id):result[name]=image_id
        else:raise OperatorError('Selected release lacks an immutable image identity.')
    return result

def selected_reference_images(root):
    path=root/'release-selection.json'
    if not path.exists():return {}
    from release_bundle import read_manifest
    read_private(path)
    selection=read_manifest(path)
    if 'reference_images' not in selection:return {}
    references=selection['reference_images']
    if not isinstance(references,dict) or set(references)!={'postgres','caddy'}:raise OperatorError('Invalid selected reference images.')
    result={}
    for name,image in references.items():
        if not isinstance(image,dict) or not all(isinstance(image.get(key),str) for key in ('tag','id')) or not re.fullmatch('ratefreak-'+name+r':[0-9A-Za-z._-]+',image.get('tag','')) or not re.fullmatch('sha256:[a-f0-9]{64}',image.get('id','')):
            raise OperatorError('Selected reference lacks an immutable image identity.')
        result[name]=image['id']
    return result

def release_images(root=None):
    names=['api','web','tools']
    selected=selected_images(root) if root is not None else {name:'ratefreak-'+name+':local' for name in names}
    values=execute(['docker','image','inspect','--format','{{.Id}}',*[selected[name] for name in names]],capture=True).splitlines()
    if len(values)!=3 or not all(re.fullmatch(r'sha256:[a-f0-9]{64}',value) for value in values):raise OperatorError('Missing or invalid release image identities.')
    return dict(zip(names,values))

def backup_release_images(root):
    """Use proved producer IDs for the frozen maintenance-image backup protocol."""
    path=root/'release-selection.json'
    if path.exists():
        from release_bundle import read_manifest
        read_private(path);selection=read_manifest(path)
        if selection.get('identity_bindings'):
            sys.path.insert(0,str(PACKAGE.parent/'release'))
            from image_identity import verified_producer_images
            def inspect(reference):
                result=subprocess.run(['docker','image','inspect',reference],text=True,capture_output=True)
                return json.loads(result.stdout)[0] if result.returncode==0 else None
            return verified_producer_images(selection,inspect)
    return release_images(root)

def require_release(root,images, allow_tmdb_pending=False, allow_igdb_pending=False):
    marker=require_ready(root, allow_tmdb_pending, allow_igdb_pending)
    if marker.get('images')!=images or marker.get('overrideSha','')!=override_signature(root):
        raise OperatorError('Release images or instance override changed; stop writers and explicitly migrate/accept the complete release.')
    return marker

def replay_state(root,images):
    if (root/'restore-pending').exists():
        receipt=root/'restore-complete.json'
        if not receipt.exists():raise OperatorError('Restore did not complete. Keep writers stopped and recover into a fresh isolated instance.')
        accepted=json.loads(read_private(receipt))
        if accepted.get('images')!=images or accepted.get('overrideSha','')!=override_signature(root):raise OperatorError('Restore receipt does not match this complete release/configuration.')
        return 'restore'
    require_release(root,images)
    return 'normal'

def stopped_writers(command,env):
    raw=execute(command+['ps','--all','--format','json'],env,capture=True).strip()
    rows=json.loads(raw) if raw.startswith('[') else [json.loads(line) for line in raw.splitlines() if line.strip()]
    writers={'api','web','caddy','migrate','tools','storage-init'}
    if any(row.get('Service') in writers and row.get('State')!='exited' for row in rows):
        raise OperatorError('Explicitly stop every application/maintenance writer before this operation, including restarting or paused containers.')

def require_prepared(root):
    path = root / 'prepared.json'
    if not path.exists() or json.loads(read_private(path)) != {'format': 3}:
        raise OperatorError('Run explicit prepare with the current release to provision TMDB/IGDB policies and storage.')

def require_database_collations(command, env):
    # A PostgreSQL major-version match does not make libc/ICU indexes safe after
    # changing the database image's OS. Check defaults and explicit collations.
    sql = """SELECT NOT EXISTS (
        SELECT 1 FROM pg_database
        WHERE datallowconn AND datcollversion IS DISTINCT FROM pg_database_collation_actual_version(oid)
    ) AND NOT EXISTS (
        SELECT 1 FROM pg_collation
        WHERE collversion IS NOT NULL AND collversion IS DISTINCT FROM pg_collation_actual_version(oid)
    );"""
    result = execute(command + ['exec', '-T', 'postgres', 'psql', '-X', '-q', '-A', '-t',
        '-v', 'ON_ERROR_STOP=1', '-U', 'postgres', '-d', 'ratefreak', '-c', sql], env, capture=True)
    if result.strip() != 't':
        raise OperatorError('Database collation versions do not match this PostgreSQL runtime. '
            'Keep writers stopped; use a reviewed logical backup and fresh-instance restore, '
            'then replay and verify. No collation version is refreshed automatically.')

def tmdb_remove(args, root, command, env):
    from entrypoint import TMDB_POLICY_ENTRY_LIMIT, valid_tmdb_identity, valid_tmdb_poster

    stopped_writers(command, env)
    if (not args.database_name.strip()
            or (not args.terminate and not valid_tmdb_identity(args.identity))
            or (args.terminate and args.poster)
            or len(args.poster) > TMDB_POLICY_ENTRY_LIMIT
            or not all(valid_tmdb_poster(poster) for poster in args.poster)):
        raise OperatorError('Provide the exact database name and a canonical TMDB identity with optional poster filenames, or request termination.')
    require_release(root, release_images(root), allow_tmdb_pending=True)
    pending = root / 'tmdb-removal-pending.json'
    intent = {'identity': args.identity, 'terminated': args.terminate, 'posters': sorted(set(args.poster))}
    if pending.exists() or pending.is_symlink():
        if json.loads(read_private(pending)) != intent:
            raise OperatorError('Repeat the pending TMDB removal with its original identity or termination and additional poster filenames.')
    else:
        write_state(pending, intent)
    action = ['--terminate'] if args.terminate else ['--block', args.identity]
    for poster in intent['posters']:
        action.extend(['--poster', poster])
    execute(command + ['run', '--rm', 'tools', 'replay', '--tmdb-maintenance', '--database-name',
                       args.database_name, *action], env)
    execute(command + ['run', '--rm', '--no-deps', 'tools', 'tmdb-clear-cache'], env)
    write_state(root / 'tmdb-removal-complete.json', {'databaseName': args.database_name, **intent})
    pending.unlink()
    sync_directory(root)
    print('TMDB policy, database removal and poster cache cleanup complete.')

def igdb_remove(args, root, command, env):
    from entrypoint import IGDB_POLICY_ENTRY_LIMIT, valid_igdb_identity, valid_igdb_poster

    stopped_writers(command, env)
    if (not args.database_name.strip()
            or (not args.terminate and not valid_igdb_identity(args.identity))
            or (args.terminate and args.poster)
            or len(args.poster) > IGDB_POLICY_ENTRY_LIMIT
            or not all(valid_igdb_poster(poster) for poster in args.poster)):
        raise OperatorError('Provide the exact database name and a canonical IGDB identity with optional poster filenames, or request termination.')
    require_release(root, release_images(root), allow_igdb_pending=True)
    pending = root / 'igdb-removal-pending.json'
    intent = {'identity': args.identity, 'terminated': args.terminate, 'posters': sorted(set(args.poster))}
    if pending.exists() or pending.is_symlink():
        if json.loads(read_private(pending)) != intent:
            raise OperatorError('Repeat the pending IGDB removal with its original identity or termination and additional poster filenames.')
    else:
        write_state(pending, intent)
    action = ['--terminate'] if args.terminate else ['--block', args.identity]
    for poster in intent['posters']:
        action.extend(['--poster', poster])
    execute(command + ['run', '--rm', 'tools', 'replay', '--igdb-maintenance', '--database-name',
                       args.database_name, *action], env)
    execute(command + ['run', '--rm', '--no-deps', 'tools', 'igdb-clear-cache'], env)
    write_state(root / 'igdb-removal-complete.json', {'databaseName': args.database_name, **intent})
    pending.unlink()
    sync_directory(root)
    print('IGDB policy, database removal and poster cache cleanup complete.')

def dispatch(args,root,config,command,env):
    operation=args.command
    if operation=='build':
        stopped_writers(command,env)
        sys.path.insert(0,str(PACKAGE.parent/'release'))
        from versioning import read_identity
        identity=read_identity(PACKAGE.parents[1])
        (PACKAGE.parents[1]/'.build-identity.json').write_text(json.dumps(identity)+'\n')
        for name in ['api','web','tools','postgres','caddy']:
            execute(['docker','build','--pull','--no-cache-filter','runtime','--build-arg','RATEFREAK_VERSION='+identity['version'],'--build-arg','RATEFREAK_REVISION='+identity['revision'],'--build-arg','RATEFREAK_OFFICIAL=false','-f',str(PACKAGE/(name+'.Dockerfile')),'-t','ratefreak-'+name+':local',str(PACKAGE.parents[1])])
        select_source(root)
    elif operation=='pull-release':
        from online_release import pull_release, validate_online
        try:
            validate_online(args.bundle)
            command,env=compose(root,config)
            stopped_writers(command,env)
            def inspect(reference):
                result=subprocess.run(['docker','image','inspect',reference],text=True,capture_output=True)
                return json.loads(result.stdout)[0] if result.returncode==0 else None
            def pull(reference):execute(['docker','pull','--platform','linux/amd64',reference])
            def tag(source,target):execute(['docker','image','tag',source,target])
            selection=pull_release(args.bundle,inspect,pull,tag)
        except (ValueError,KeyError,TypeError) as error:
            raise OperatorError('Online release validation failed; previous selection is preserved.') from error
        activate_selection(root,selection)
        print('Release pulled and verified. Explicitly prepare and migrate before starting writers.')
    elif operation=='load-release':
        stopped_writers(command,env)
        from release_bundle import load_bundle
        def inspect(tag):
            result=subprocess.run(['docker','image','inspect',tag],text=True,capture_output=True)
            return json.loads(result.stdout)[0] if result.returncode==0 else None
        def load(path):execute(['docker','image','load','--input',str(path)])
        try:selection=load_bundle(args.bundle,inspect,load,current_selection=(json.loads(read_private(root/'release-selection.json')) if (root/'release-selection.json').exists() else None))
        except (ValueError,KeyError,TypeError) as error:raise OperatorError('Release validation failed; previous selection is preserved.') from error
        # A new selection never carries migration acceptance from another candidate.
        activate_selection(root,selection)
        print('Release loaded. Explicitly prepare and migrate before starting writers.')
    elif operation=='prepare':
        stopped_writers(command,env)
        execute(command+['run','--rm','--no-deps','storage-init'],env)
        write_state(root/'prepared.json',{'format':3})
    elif operation=='migrate':
        stopped_writers(command,env)
        require_prepared(root)
        # Remove prior acceptance BEFORE attempting DDL so a failed upgrade cannot restart.
        if (root/'migrated.json').exists():(root/'migrated.json').unlink()
        execute(command+['up','-d','--wait','postgres'],env)
        require_database_collations(command, env)
        execute(command+['run','--rm','migrate'],env)
        write_state(root/'migrated.json',{'images':release_images(root),'overrideSha':override_signature(root)})
    elif operation=='enable-deletion':
        stopped_writers(command,env)
        write_state(root/'journal-policy.json',{'independentReplicationConfirmed':True})
        print('Operator journal replication acknowledgment recorded. Start applies the deletion configuration; continue monitoring replication.')
    elif operation=='backup':
        stopped_writers(command,env)
        images=release_images(root)
        require_release(root,images)
        destination=safe_path(args.output)
        if destination.exists():raise OperatorError('Use a new backup destination; existing paths are never overwritten.')
        private_directory(destination)
        extra=['-e','RATEFREAK_RELEASE_IMAGES='+json.dumps(backup_release_images(root),separators=(',',':')),'-e','RATEFREAK_OPERATOR_UID='+str(os.getuid()),'-e','RATEFREAK_OPERATOR_GID='+str(os.getgid())]
        execute(command+['run','--rm','--user','0:0','-v',str(destination)+':/backup',*extra,'tools','backup'],env)
    elif operation=='restore':
        stopped_writers(command,env)
        if (root/'migrated.json').exists() or (root/'restore-pending').exists():raise OperatorError('Restore requires a fresh isolated instance; never restore over an existing installation.')
        require_prepared(root)
        source=safe_path(args.backup);journal=safe_path(args.journal)
        if not source.is_dir() or not journal.is_file():raise OperatorError('Supply a backup directory and the protected current journal.')
        if not args.tmdb_policy.is_absolute():
            raise OperatorError('Supply an absolute path to the protected current independent TMDB policy.')
        policy = safe_path(args.tmdb_policy)
        if (not policy.is_file() or policy.is_relative_to(source)
                or policy == root / 'independent/tmdb/tmdb-policy.json'):
            raise OperatorError('Supply the protected current TMDB policy independently of the snapshot and restore target.')
        if not args.igdb_policy.is_absolute():
            raise OperatorError('Supply an absolute path to the protected current independent IGDB policy.')
        igdb_policy = safe_path(args.igdb_policy)
        if (not igdb_policy.is_file() or igdb_policy.is_relative_to(source)
                or igdb_policy == root / 'independent/igdb/igdb-policy.json'):
            raise OperatorError('Supply the protected current IGDB policy independently of the snapshot and restore target.')
        # Preflight integrity before creating/restoring any target database data.
        sys.path.insert(0,str(PACKAGE))
        from maintenance import validate_backup, MaintenanceError
        try:validate_backup(source,backup_release_images(root))
        except (MaintenanceError,ValueError,OSError):raise OperatorError('Backup integrity/release validation failed; target untouched.') from None
        exclusive_file(root/'restore-pending',b'Keep traffic stopped until replay succeeds.\n')
        execute(command+['up','-d','--wait','postgres'],env)
        execute(command+['run','--rm','--user','0:0','-e','RATEFREAK_RELEASE_IMAGES='+json.dumps(backup_release_images(root),separators=(',',':')),'-v',str(source)+':/backup:ro','-v',str(journal)+':/current-journal:ro','-v',str(policy)+':/current-tmdb-policy:ro','-v',str(igdb_policy)+':/current-igdb-policy:ro','tools','restore'],env)
        write_state(root/'restore-complete.json',{'images':release_images(root),'overrideSha':override_signature(root)})
    elif operation=='replay':
        stopped_writers(command,env)
        images=release_images(root)
        state=replay_state(root,images)
        execute(command+['run','--rm','tools','replay','--replay-account-erasures','--database-name',args.database_name,'--confirm-erasure-replay'],env)
        execute(command+['run','--rm','tools','verify-replay'],env)
        if state=='restore':
            write_state(root/'migrated.json',{'images':images,'overrideSha':override_signature(root)})
            (root/'restore-pending').unlink();sync_directory(root)
    elif operation=='tmdb-remove':
        tmdb_remove(args, root, command, env)
    elif operation=='igdb-remove':
        igdb_remove(args, root, command, env)
    elif operation=='start':
        require_release(root,release_images(root))
        stopped_writers(command, env)
        # Require the local TLS choice to be explicit in the edge configuration.
        if args.ingress=='caddy' and urlsplit(config['origin']).port not in (None,443):raise OperatorError('Custom public ports require an operator-managed ingress configuration.')
        execute(command+['up','-d','--wait','postgres'],env)
        require_database_collations(command, env)
        if args.ingress=='caddy' and config['localTls']:
            env['RATEFREAK_CADDY_TLS']='tls internal'
        else:env['RATEFREAK_CADDY_TLS']=''
        write_state(root/'deployment.json',{'ingress':args.ingress})
        services=['api','web']+(['caddy'] if args.ingress=='caddy' else [])
        execute(command+['up','-d','--wait',*services],env)
    elif operation in ['stop','status']:
        saved=root/'deployment.json'
        ingress=json.loads(read_private(saved)).get('ingress') if saved.exists() else None
        command,env=compose(root,config,ingress)
        execute(command+(['stop'] if operation=='stop' else ['ps']),env)
    else:raise OperatorError('Unknown maintenance operation.')

if __name__=='__main__':sys.exit(main())
