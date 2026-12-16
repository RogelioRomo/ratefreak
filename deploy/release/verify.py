#!/usr/bin/env python3
"""Run release checks and retain command results; no publication permissions."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from versioning import read_identity

def assert_executed(path):
    tree=ET.parse(path);counters=tree.find('.//{*}Counters')
    if counters is None or int(counters.get('total','0'))<1 or counters.get('total')!=counters.get('executed') or int(counters.get('failed','0')) or int(counters.get('notExecuted','0')):
        raise ValueError('Missing, failed or skipped backend tests: '+path.name)

def failure_diagnostics(tree, suite):
    """Export code identifiers and known exception types, never raw diagnostics."""
    known_exceptions = {'InvalidOperationException', 'ArgumentException',
        'ArgumentNullException', 'DockerApiException', 'NpgsqlException',
        'PostgresException', 'HttpRequestException', 'SocketException',
        'TimeoutException', 'IOException', 'AuthenticationException',
        'TypeInitializationException', 'FileNotFoundException', 'AssertException',
        'EqualException', 'TrueException', 'FalseException'}
    methods = {}
    for test in tree.findall('.//{*}UnitTest'):
        method = test.find('{*}TestMethod')
        if method is None:
            continue
        name = method.get('className', method.get('class', '')) + '.' + method.get('name', '')
        if re.fullmatch(r'RateFreak\.[A-Za-z0-9_.]+', name):
            methods[test.get('id')] = name
    failures = []
    for result in tree.findall('.//{*}UnitTestResult'):
        if result.get('outcome') != 'Failed':
            continue
        message = result.find('.//{*}Message')
        text = message.text or '' if message is not None else ''
        types = sorted(set(re.findall(r'\b[A-Za-z][A-Za-z0-9]*Exception\b', text)) & known_exceptions)
        row = {'method': methods.get(result.get('testId'), 'unavailable'),
               'exceptionTypes': types}
        if 'DockerApiException' in types:
            # Fixed labels and protocol numbers only; never export the response body.
            statuses = re.findall(r'status code[=: ]+[\x27\"]?([A-Za-z]+|[1-5][0-9]{2})\b', text, re.IGNORECASE)
            allowed_statuses = {'BadRequest', 'Unauthorized', 'Forbidden', 'NotFound',
                'Conflict', 'TooManyRequests', 'InternalServerError', 'ServiceUnavailable'}
            row['dockerStatus'] = sorted({s for s in statuses if s in allowed_statuses or re.fullmatch(r'[1-5][0-9]{2}', s)})
            reasons = {
                'api-version-too-old': r'client version .*? is too old|minimum supported api version',
                'registry-rate-limit': r'toomanyrequests|too many requests|pull rate limit',
                'image-access-denied': r'pull access denied|requested access .*? denied|unauthorized',
                'image-not-found': r'manifest unknown|manifest .*? not found|no such image',
                'disk-full': r'no space left on device',
                'container-not-found': r'no such container',
                'network-failure': r'network is unreachable|connection refused|i/o timeout|tls handshake timeout',
                'port-conflict': r'port is already allocated|address already in use',
            }
            row['dockerReasons'] = sorted(label for label, pattern in reasons.items() if re.search(pattern, text, re.IGNORECASE))
            row['dockerApiVersions'] = sorted(set(re.findall(r'(?:client version|minimum supported api version is) (1\.[0-9]{1,3})\b', text, re.IGNORECASE)))
        if row not in failures:
            failures.append(row)
        if len(failures) == 20:
            break
    return {'suite': suite, 'samples': failures}

def export_summary(reports,destination):
    raw=json.loads((reports/'verification.json').read_text())
    identity=raw.get('identity',{})
    summary={'schema':1,'identity':{key:identity.get(key) for key in ['version','revision','official','dirty']},
             'complete':raw.get('complete') is True,'checks':[],'tests':[]}
    for check in raw.get('checks',[]):
        summary['checks'].append({'check':check['check'],'exitCode':check['exitCode']})
    for path in sorted(reports.glob('*.trx')):
        tree=ET.parse(path);counters=tree.find('.//{*}Counters')
        if counters is None:summary['complete']=False;continue
        summary['tests'].append({'suite':path.stem,**{key:int(counters.get(value,'0')) for key,value in [('total','total'),('executed','executed'),('passed','passed'),('failed','failed'),('skipped','notExecuted')]}})
        if int(counters.get('failed','0')):
            summary.setdefault('failureDiagnostics',[]).append(failure_diagnostics(tree,path.stem))
    destination.mkdir(parents=True,exist_ok=True)
    (destination/'verification.json').write_text(json.dumps(summary,sort_keys=True,indent=2)+'\n')
    return summary

def verify(root,reports,tag=None,public_reports=None):
    reports.mkdir(parents=True,exist_ok=False);results=[];identity=read_identity(root,tag)
    scratch=tempfile.TemporaryDirectory(prefix="ratefreak-release-verify-");temporary=Path(scratch.name)
    complete=False
    commands=[('restore',['dotnet','restore','RateFreak.sln']),('tools',['dotnet','tool','restore']),('web-install',['pnpm','--dir','web','install','--frozen-lockfile'])]
    for project in ['UnitTests','ProviderContractTests','IntegrationTests']:
        commands.append((project,['dotnet','test','tests/RateFreak.'+project,'--no-restore','--logger','trx;LogFileName='+project+'.trx','--results-directory',str(reports)]))
    for name,directory in [('operator','deploy/self-host'),('release','deploy/release'),('compliance','deploy/compliance')]:commands.append((name,[sys.executable,'-m','unittest','discover','-s',directory,'-p','test_*.py']))
    for name in ['lint','typecheck','test','build']:commands.append(('web-'+name,['pnpm','--dir','web',name]))
    commands.append(('api-publish',['dotnet','publish','src/RateFreak.Api','-c','Release','--no-restore','-o',str(temporary/'api-publish')]))
    commands.append(('model',['dotnet','ef','migrations','has-pending-model-changes','--project','src/RateFreak.Infrastructure','--startup-project','src/RateFreak.Api']))
    environment=os.environ.copy();environment['ConnectionStrings__Default']='Host=127.0.0.1;Database=release_model_only;Username=release_model_only'
    environment['Authentication__DataProtectionKeysPath']=str(temporary/'model-keys')
    try:
        for name,command in commands:
            print('Verifying '+name,flush=True)
            with (reports/(name+'.log')).open('w') as log:
                result=subprocess.run(command,cwd=root,env=environment,stdout=log,stderr=subprocess.STDOUT)
            results.append({'check':name,'exitCode':result.returncode})
            if result.returncode:raise ValueError('Verification failed: '+name)
        for path in reports.glob('*.trx'):assert_executed(path)
        if len(list(reports.glob('*.trx')))!=3:raise ValueError('Missing backend test result files.')
        complete=True
    finally:
        (reports/'verification.json').write_text(json.dumps({'identity':identity,'checks':results,'complete':complete},indent=2)+'\n')
        if public_reports is not None:
            public=export_summary(reports,public_reports)
            if public.get('failureDiagnostics'):
                print(json.dumps({'failureDiagnostics':public['failureDiagnostics']},sort_keys=True),flush=True)
        scratch.cleanup()
    return results

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--report-directory',required=True,type=Path);parser.add_argument('--repository',type=Path,default=Path(__file__).resolve().parents[2]);parser.add_argument('--tag');parser.add_argument('--public-report-directory',type=Path);args=parser.parse_args()
    try:verify(args.repository.resolve(),args.report_directory.resolve(),args.tag,args.public_report_directory)
    except (OSError,ValueError,subprocess.CalledProcessError) as error:parser.exit(1,str(error)+'\n')
