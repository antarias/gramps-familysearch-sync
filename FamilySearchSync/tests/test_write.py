""" writes to FamilySearch: bodies, sending without repeats, the log """
import io
import json
import os
import tempfile
import unittest
import urllib.error

import helpers  # noqa: F401

from fssync.fsclient import FsError, Session
from fssync.fsclient import write


class FakeResponse:
  def __init__(self, status, headers=None, body=b''):
    self.status = status
    self.headers = headers or {}
    self._body = body

  def read(self):
    return self._body


class Opener:
  """ answers in order; records the requests """
  def __init__(self, *answers):
    self.answers = list(answers)
    self.requests = []

  def __call__(self, request, timeout=None):
    self.requests.append(request)
    answer = self.answers.pop(0)
    if isinstance(answer, Exception):
      raise answer
    if answer.status >= 400:
      raise urllib.error.HTTPError(request.full_url, answer.status, 'x', answer.headers,
                                   io.BytesIO(answer._body))
    return answer


class BodiesTest(unittest.TestCase):

  def test_source_description(self):
    body = write.source_description(' Parish book  of births ', 'Book 3, folio 12',
                                    'https://example.org/r/1', 'note', 'My research')
    item = body['sourceDescriptions'][0]
    self.assertEqual(item['titles'], [{'value': 'Parish book of births'}])
    self.assertEqual(item['about'], 'https://example.org/r/1')
    self.assertEqual(item['citations'], [{'value': 'Book 3, folio 12'}])
    self.assertEqual(item['attribution'], {'changeMessage': 'My research'})

  def test_reason_and_title_required(self):
    with self.assertRaises(ValueError):
      write.source_description('Title', url='https://x.org', reason=' ')
    with self.assertRaises(ValueError):
      write.source_description('', url='https://x.org', reason='why')
    with self.assertRaises(ValueError):
      write.source_description('Title', reason='why')        # no URL
    with self.assertRaises(ValueError):
      write.person_source('KA00-001', 'S1', '')

  def test_person_source(self):
    body = write.person_source('KA00-001', 'QDS-1', 'Same family')
    source = body['persons'][0]['sources'][0]
    self.assertEqual(body['persons'][0]['id'], 'KA00-001')
    self.assertTrue(source['description'].endswith('/platform/sources/descriptions/QDS-1'))
    self.assertEqual(source['attribution']['changeMessage'], 'Same family')

  def test_preview_has_no_token(self):
    text = write.attach_source('KA00-001', 'QDS-1', 'why').preview()
    self.assertIn('POST https://api.familysearch.org/platform/tree/persons/KA00-001', text)
    self.assertNotIn('Bearer', text)


class SendTest(unittest.TestCase):

  def setUp(self):
    self.folder = tempfile.mkdtemp(prefix='fssync-write-')
    self.log = os.path.join(self.folder, 'writes.jsonl')

  def entries(self):
    with open(self.log, encoding='utf-8') as log:
      return [json.loads(line) for line in log]

  def test_created(self):
    opener = Opener(FakeResponse(201, {'Location': 'https://api.familysearch.org/platform/'
                                       'sources/descriptions/QDS-9', 'X-Entity-Id': 'QDS-9'}))
    session = Session('secret-token', opener=opener, sleep=lambda s: None)
    done = write.send(session, write.create_source('Title', url='https://x.org', reason='why'), self.log)
    self.assertEqual((done.status, done.entity_id), (201, 'QDS-9'))
    request = opener.requests[0]
    self.assertEqual(request.get_method(), 'POST')
    self.assertEqual(request.get_header('Content-type'), 'application/x-gedcomx-v1+json')
    self.assertEqual([e['event'] for e in self.entries()], ['send', 'done'])
    with open(self.log, encoding='utf-8') as log:
      self.assertNotIn('secret-token', log.read())

  def test_delete_reason_header(self):
    opener = Opener(FakeResponse(204))
    session = Session('t', opener=opener, sleep=lambda s: None)
    write.send(session, write.delete_source('QDS-9', 'test done'), self.log)
    self.assertEqual(opener.requests[0].get_method(), 'DELETE')
    self.assertEqual(opener.requests[0].get_header('X-reason'), 'test done')

  def test_refused_with_message(self):
    body = json.dumps({'errors': [{'code': 403, 'message': 'Not authorized for writes'}]})
    session = Session('t', opener=Opener(FakeResponse(403, body=body.encode())),
                      sleep=lambda s: None)
    with self.assertRaises(FsError) as raised:
      write.send(session, write.create_source('Title', url='https://x.org', reason='why'), self.log)
    self.assertEqual(raised.exception.status, 403)
    self.assertIn('Not authorized for writes', str(raised.exception))
    self.assertEqual(self.entries()[-1]['event'], 'error')

  def test_never_repeated_after_5xx_or_network_error(self):
    for answer in (FakeResponse(503), urllib.error.URLError('down')):
      opener = Opener(answer, FakeResponse(201))
      session = Session('t', opener=opener, sleep=lambda s: None)
      with self.assertRaises(FsError):
        write.send(session, write.create_source('Title', url='https://x.org', reason='why'))
      self.assertEqual(len(opener.requests), 1)

  def test_429_retried(self):
    opener = Opener(FakeResponse(429, {'Retry-After': '1'}), FakeResponse(201, {'X-Entity-Id': 'Q'}))
    session = Session('t', opener=opener, sleep=lambda s: None)
    self.assertEqual(write.send(session, write.create_source('T', url='https://x.org', reason='w')).entity_id, 'Q')
    self.assertEqual(len(opener.requests), 2)

  def test_only_familysearch_hosts(self):
    session = Session('t', opener=Opener(), sleep=lambda s: None)
    with self.assertRaises(FsError):
      session.send('POST', 'https://example.org/x', body={})


if __name__ == '__main__':
  unittest.main()
