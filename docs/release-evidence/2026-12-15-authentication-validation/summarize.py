import json,xml.etree.ElementTree as E
r=E.parse('/scratch/results/authentication.trx').getroot();n={'t':'http://microsoft.com/schemas/VisualStudio/TeamTest/2010'}
c=r.find('t:ResultSummary/t:Counters',n)
results=[{'test':x.get('testName'),'outcome':x.get('outcome')} for x in r.findall('t:Results/t:UnitTestResult',n)]
print('AUTHENTICATION_RECEIPT='+json.dumps({'counts':c.attrib,'tests':results},sort_keys=True),flush=True)
