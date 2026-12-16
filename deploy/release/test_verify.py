import json
from pathlib import Path
import tempfile
import unittest
from verify import export_summary
class PublicReportTests(unittest.TestCase):
    def test_public_summary_omits_hostnames_paths_and_raw_process_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);raw=root/'raw';raw.mkdir();public=root/'public'
            (raw/'verification.json').write_text(json.dumps({'identity':{'version':'0.1.0','revision':'a'*40,'official':True,'dirty':False},'checks':[{'check':'UnitTests','exitCode':0}],'complete':True}))
            (raw/'UnitTests.trx').write_text('<TestRun computerName="private-host"><ResultSummary><Counters total="2" executed="2" passed="2" failed="0" notExecuted="0" /></ResultSummary><UnitTestResult storage="/home/operator/private/repo" /></TestRun>')
            (raw/'UnitTests.log').write_text('private secret diagnostic')
            export_summary(raw,public)
            text=(public/'verification.json').read_text()
            self.assertNotIn('private',text);self.assertNotIn('/home',text);self.assertNotIn('computerName',text)
            self.assertEqual(json.loads(text)['tests'][0]['passed'],2)
            self.assertEqual([p.name for p in public.iterdir()],['verification.json'])

    def test_failed_tests_export_only_methods_and_known_exception_types(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);raw=root/'raw';raw.mkdir();public=root/'public'
            (raw/'verification.json').write_text(json.dumps({'checks':[], 'complete':False}))
            (raw/'IntegrationTests.trx').write_text('''<TestRun xmlns="http://microsoft.com/schemas/VisualStudio/TeamTest/2010">
              <TestDefinitions><UnitTest id="one"><TestMethod className="RateFreak.IntegrationTests.AccountTests" name="Account_flow" /></UnitTest></TestDefinitions>
              <Results><UnitTestResult testId="one" testName="private-fixture-value" outcome="Failed"><Output><ErrorInfo><Message>System.InvalidOperationException: private secret /home/private
              Npgsql.NpgsqlException: Host=private-host;Password=private-password
              privateSecretException</Message><StackTrace>/home/private/source.cs</StackTrace></ErrorInfo></Output></UnitTestResult></Results>
              <ResultSummary><Counters total="1" executed="1" passed="0" failed="1" notExecuted="0" /></ResultSummary>
            </TestRun>''')
            summary=export_summary(raw,public)
            self.assertEqual(summary['failureDiagnostics'],[{'suite':'IntegrationTests','samples':[
                {'method':'RateFreak.IntegrationTests.AccountTests.Account_flow',
                 'exceptionTypes':['InvalidOperationException','NpgsqlException']}]}])
            text=(public/'verification.json').read_text()
            self.assertNotIn('private',text)
            self.assertNotIn('Password',text)

    def test_docker_failure_exports_status_and_fixed_reason_without_response_body(self):
        from verify import failure_diagnostics
        import xml.etree.ElementTree as ET
        tree=ET.fromstring('''<TestRun><UnitTestResult outcome="Failed"><Message>
          Docker.DotNet.DockerApiException: Docker API responded with status code=BadRequest,
          response={"message":"client version 1.41 is too old. Minimum supported API version is 1.44 private-password /home/private"}
          </Message></UnitTestResult></TestRun>''')
        result=failure_diagnostics(tree,'IntegrationTests')['samples'][0]
        self.assertEqual(result['dockerStatus'],['BadRequest'])
        self.assertEqual(result['dockerReasons'],['api-version-too-old'])
        self.assertEqual(result['dockerApiVersions'],['1.41','1.44'])
        self.assertNotIn('private',json.dumps(result))
