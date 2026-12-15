#
# FamilySearch Sync - Copyright © 2026 Antonio Arias - GPL-3.0-or-later
#
"""
Write test (experimental): checks whether the sign-in can write to
FamilySearch, with the smallest changes that can be undone.

Test 1 creates a source in the user's own Source Box and deletes it: the
shared Family Tree is not touched. Test 2 creates a source and attaches it
to one Family Tree person; "Undo" removes the reference and the source.
Every request is shown before it is sent, needs a confirmation, and is
logged in <Gramps user folder>/familysearch-sync/writes.jsonl.
"""
import os

from gi.repository import Gtk

from gramps.gui.dialog import QuestionDialog2, WarningDialog
from gramps.gui.plug import tool

from fssync import auth
from fssync.fsclient import write
from fssync.fsclient.errors import FsError, SessionExpired
from fssync.gramps_adapter.reader import get_fsid
from fssync.ui.cache import cache_folder
from fssync.ui.i18n import _
from fssync.ui.signin import SignInDialog
from fssync.ui.worker import Job

TEST_REASON = 'FamilySearch Sync write test (deleted right after)'
TEST_URL = 'https://github.com/antarias/gramps-familysearch-sync'


def log_path():
  return os.path.join(cache_folder(), 'writes.jsonl')


class WriteTestOptions(tool.ToolOptions):
  pass


class WriteTestTool(tool.Tool):

  def __init__(self, dbstate, user, options_class, name, callback=None):
    tool.Tool.__init__(self, dbstate, options_class, name)
    self.uistate = user.uistate
    self.job = None
    self.done = None                  # (pid, reference id, source id) of test 2
    self._build()

  # ---------------------------------------------------------------- window
  def _build(self):
    parent = self.uistate.window if self.uistate else None
    dialog = self.dialog = Gtk.Dialog(title=_('FamilySearch Sync: Write test'),
                                      transient_for=parent)
    dialog.add_button(_('_Close'), Gtk.ResponseType.CLOSE)
    dialog.connect('response', lambda d, r: d.destroy())
    dialog.set_default_size(760, 680)
    box = dialog.get_content_area()
    box.set_spacing(8)
    box.set_border_width(10)
    intro = Gtk.Label(label=_(
        'Experimental. Checks whether FamilySearch accepts changes from this addon. '
        'Every request is shown before it is sent and needs your confirmation; '
        'everything is logged in %s.') % log_path())
    intro.set_line_wrap(True)
    intro.set_xalign(0)
    box.pack_start(intro, False, False, 0)

    one = Gtk.Button(label=_('Test 1: create a test source in my Source Box, then delete it'))
    one.set_tooltip_text(_('Only your Source Box is used; the Family Tree is not touched.'))
    one.connect('clicked', lambda b: self._test_one())
    box.pack_start(one, False, False, 0)

    frame = Gtk.Frame(label=_('Test 2: attach a source of my research to a Family Tree person'))
    grid = Gtk.Grid(column_spacing=8, row_spacing=6, margin=8)
    self.fields = {}
    active = self._active_fsid()
    for row, (key, label, value) in enumerate((
        ('pid', _('FamilySearch ID'), active),
        ('title', _('Source title'), ''),
        ('citation', _('Citation'), ''),
        ('url', _('URL (record or catalogue)'), ''),
        ('reason', _('Reason for the change'), ''))):
      grid.attach(Gtk.Label(label=label, xalign=0), 0, row, 1, 1)
      entry = Gtk.Entry(text=value, hexpand=True)
      grid.attach(entry, 1, row, 1, 1)
      self.fields[key] = entry
    buttons = Gtk.Box(spacing=6)
    self.send_button = Gtk.Button(label=_('Preview and send…'))
    self.send_button.connect('clicked', lambda b: self._test_two())
    self.undo_button = Gtk.Button(label=_('Undo test 2'))
    self.undo_button.set_sensitive(False)
    self.undo_button.connect('clicked', lambda b: self._undo_two())
    buttons.pack_start(self.send_button, False, False, 0)
    buttons.pack_start(self.undo_button, False, False, 0)
    grid.attach(buttons, 1, 5, 1, 1)
    frame.add(grid)
    box.pack_start(frame, False, False, 0)

    self.output = Gtk.TextView(editable=False, monospace=True)
    self.output.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
    scrolled = Gtk.ScrolledWindow(vexpand=True)
    scrolled.add(self.output)
    box.pack_start(scrolled, True, True, 0)
    dialog.show_all()

  def _active_fsid(self):
    try:
      handle = self.uistate.get_active('Person')
      person = self.db.get_person_from_handle(handle) if handle else None
      return (get_fsid(person) or '') if person else ''
    except Exception:
      return ''

  def say(self, text):
    buffer = self.output.get_buffer()
    buffer.insert(buffer.get_end_iter(), text + '\n\n')
    self.output.scroll_to_iter(buffer.get_end_iter(), 0, False, 0, 0)

  # ---------------------------------------------------------------- flow
  def _confirm(self, writes):
    text = '\n\n'.join(w.title + ':\n' + w.preview() for w in writes)
    self.say(_('Preview:') + '\n' + text)
    return QuestionDialog2(_('Send to FamilySearch?'), text, _('_Send'), _('_Cancel'),
                           parent=self.dialog).run()

  def _with_session(self, then):
    session = auth.SignIn.current()
    if session is not None:
      then(session)
    else:
      SignInDialog(self.dialog, then)

  def _run(self, steps, on_done=None):
    """ steps(session, report) runs in a thread; report(text) writes in the window """
    if self.job is not None:
      return

    def start(session):
      self.job = Job(on_finish=finished, on_error=failed)
      self.job.start(lambda job: steps(session, lambda text: job.main(self.say, text)))

    def finished(result):
      self.job = None
      if on_done:
        on_done(result)

    def failed(error):
      self.job = None
      if isinstance(error, SessionExpired):
        auth.SignIn.forget()
      self.say(_('Stopped: %s') % error)
    self._with_session(start)

  def _test_one(self):
    create = write.create_source('FamilySearch Sync write test', url=TEST_URL,
                                 reason=TEST_REASON)
    if not self._confirm([create]):
      return

    def steps(session, report):
      made = write.send(session, create, log_path())
      report(_('Created in your Source Box: %s (HTTP %d). The sign-in CAN write.')
             % (made.entity_id or '?', made.status))
      if made.entity_id:
        gone = write.send(session, write.delete_source(made.entity_id, TEST_REASON), log_path())
        report(_('Deleted again (HTTP %d).') % gone.status)
      else:
        report(_('No id came back: delete "FamilySearch Sync write test" from your '
                 'Source Box by hand.'))
    self._run(steps)

  def _test_two(self):
    values = {key: entry.get_text().strip() for key, entry in self.fields.items()}
    if not all(values[k] for k in ('pid', 'title', 'url', 'reason')):
      WarningDialog(_('Fill in the FamilySearch ID, the source title, its URL and the reason.'),
                    parent=self.dialog)
      return
    try:
      create = write.create_source(values['title'], values['citation'], values['url'],
                                   reason=values['reason'])
      attach = write.attach_source(values['pid'], '<new source id>', values['reason'])
    except ValueError as error:
      WarningDialog(str(error), parent=self.dialog)
      return
    if not self._confirm([create, attach]):
      return

    def steps(session, report):
      made = write.send(session, create, log_path())
      report(_('Source created in your Source Box: %s (HTTP %d).') % (made.entity_id, made.status))
      if not made.entity_id:
        raise FsError('FamilySearch did not return the id of the new source')
      linked = write.send(session, write.attach_source(values['pid'], made.entity_id,
                                                       values['reason']), log_path())
      report(_('Attached to %s: reference %s (HTTP %d). Check it on FamilySearch.')
             % (values['pid'], linked.entity_id or '?', linked.status))
      return values['pid'], linked.entity_id, made.entity_id

    def done(result):
      self.done = result
      self.undo_button.set_sensitive(bool(result and result[1]))
    self._run(steps, done)

  def _undo_two(self):
    if not self.done:
      return
    pid, reference, source = self.done
    reason = 'Undo: FamilySearch Sync write test'
    detach = write.detach_source(pid, reference, reason)
    delete = write.delete_source(source, reason)
    if not self._confirm([detach, delete]):
      return

    def steps(session, report):
      gone = write.send(session, detach, log_path())
      report(_('Reference removed from %s (HTTP %d).') % (pid, gone.status))
      gone = write.send(session, delete, log_path())
      report(_('Source deleted from your Source Box (HTTP %d).') % gone.status)

    def done(result):
      self.done = None
      self.undo_button.set_sensitive(False)
    self._run(steps, done)
