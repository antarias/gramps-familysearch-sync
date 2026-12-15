#
# FamilySearch Sync - Copyright © 2026 Antonio Arias - GPL-3.0-or-later
#
"""
Writes to FamilySearch, one small change at a time (experimental).

The request bodies are built by pure functions (tested without network) and
shown to the user before anything is sent. Each write and its answer are
appended to a local log (JSON lines) without the session token.

Endpoints, from developers.familysearch.org:
- POST   /platform/sources/descriptions                       create a source in the user's Source Box
- DELETE /platform/sources/descriptions/{sdid}                delete it
- POST   /platform/tree/persons/{pid}  {"persons":[{"sources"}]} attach a source to a person
- DELETE /platform/tree/persons/{pid}/source-references/{id}  detach it
"""
import datetime
import json
import os
from dataclasses import dataclass, field
from typing import Optional

from .session import API, _header

SOURCES = '/platform/sources/descriptions'


def _(text):                      # titles stay in English (they also go to the log)
  return text


@dataclass
class Write:
  """ one request: what is shown to the user and what is sent """
  title: str                      # for the preview and the log
  method: str                     # POST or DELETE
  path: str
  body: Optional[dict] = None
  reason: str = ''                # X-Reason header (deletes)

  def preview(self):
    text = '%s %s%s' % (self.method, API, self.path)
    if self.reason:
      text += '\nX-Reason: %s' % self.reason
    if self.body is not None:
      text += '\n' + json.dumps(self.body, indent=2, ensure_ascii=False)
    return text


@dataclass
class Written:
  status: int
  entity_id: str = ''             # X-Entity-Id of what was created
  location: str = ''
  body: Optional[object] = None
  extra: dict = field(default_factory=dict)


def _clean(text):
  return ' '.join((text or '').split())


def source_description(title, citation='', url='', note='', reason=''):
  """ body of a new source description (Source Box) """
  title = _clean(title)
  if not title:
    raise ValueError('a source needs a title')
  if not _clean(reason):
    raise ValueError('a change reason is required')
  url = _clean(url)
  if not url.startswith(('https://', 'http://')):
    raise ValueError('a source needs a URL (the API requires one in "about")')
  description = {'about': url, 'titles': [{'value': title}],
                 'attribution': {'changeMessage': _clean(reason)}}
  if _clean(citation):
    description['citations'] = [{'value': _clean(citation)}]
  if (note or '').strip():
    description['notes'] = [{'text': note.strip()}]
  return {'sourceDescriptions': [description]}


def person_source(pid, source_id, reason):
  """ body that attaches the source description `source_id` to person `pid` """
  if not pid or not source_id:
    raise ValueError('a person and a source are needed')
  if not _clean(reason):
    raise ValueError('a change reason is required')
  return {'persons': [{'id': pid, 'sources': [{
      'description': API + SOURCES + '/' + source_id,
      'attribution': {'changeMessage': _clean(reason)}}]}]}


def create_source(title, citation='', url='', note='', reason=''):
  return Write(_('Create the source "%s" in your Source Box') % _clean(title), 'POST',
               SOURCES, source_description(title, citation, url, note, reason))


def delete_source(source_id, reason):
  return Write(_('Delete the source %s from your Source Box') % source_id, 'DELETE',
               SOURCES + '/' + source_id, reason=_clean(reason))


def attach_source(pid, source_id, reason):
  return Write(_('Attach the source %s to the person %s') % (source_id, pid), 'POST',
               '/platform/tree/persons/' + pid, person_source(pid, source_id, reason))


def detach_source(pid, reference_id, reason):
  return Write(_('Remove the source reference %s from the person %s') % (reference_id, pid),
               'DELETE', '/platform/tree/persons/%s/source-references/%s' % (pid, reference_id),
               reason=_clean(reason))


def send(session, write, log_path=None):
  """ send one Write with the session -> Written; logged before and after """
  _log(log_path, {'event': 'send', 'title': write.title, 'method': write.method,
                  'path': write.path, 'body': write.body, 'reason': write.reason})
  try:
    answer = session.send(write.method, write.path, body=write.body,
                          reason=write.reason or None)
  except Exception as error:
    _log(log_path, {'event': 'error', 'title': write.title, 'status': getattr(error, 'status', None),
                    'error': str(error)})
    raise
  entity = _header(answer.headers, 'X-Entity-Id') or ''
  location = _header(answer.headers, 'Location') or ''
  if not entity and location:
    entity = location.rstrip('/').rsplit('/', 1)[-1]
  _log(log_path, {'event': 'done', 'title': write.title, 'status': answer.status,
                  'entity_id': entity, 'location': location})
  return Written(answer.status, entity, location, answer.body)


def _log(path, entry):
  if not path:
    return
  entry = dict(entry, time=datetime.datetime.now().isoformat(timespec='seconds'))
  os.makedirs(os.path.dirname(path), exist_ok=True)
  with open(path, 'a', encoding='utf-8') as log:
    log.write(json.dumps(entry, ensure_ascii=False) + '\n')


__all__ = ['Write', 'Written', 'source_description', 'person_source', 'create_source',
           'delete_source', 'attach_source', 'detach_source', 'send']
