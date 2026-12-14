"""Screen 8: Settings. Values are stored in the app DB and override config.toml (CLI + scheduled job too)."""

from __future__ import annotations

import logging
import os
from PySide6.QtCore import QTime
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QDoubleSpinBox, QFileDialog, QFormLayout, QHBoxLayout,
                               QHeaderView, QInputDialog, QLineEdit, QTableWidget, QTableWidgetItem, QTimeEdit)

from ...alerts.templates import SUBJECTS
from ...config import email_time
from ...services import auth
from ...services.auth import PermissionDenied
from ...services import clear_project, projects, weekly_ai
from ...services.settings import fetch_holidays, install_schedule, save_ai_settings, save_settings
from ...services.sync import SyncService
from ..dialogs import confirm, error, info
from ..i18n import t
from ..widgets import DatePicker, button, card, label
from .base import Screen, clear_layout

log = logging.getLogger(__name__)


def _norm_path(path) -> str:
    return os.path.normcase(os.path.abspath(os.path.normpath(str(path))))


def _same_path(text: str, path) -> bool:
    """Slashes ('/' from the file dialog, backslashes in the field) and letter case may differ for the same
    file on Windows: the same file means no change (no sync restart)."""
    return path is not None and _norm_path(text) == _norm_path(path)


def _table(headers, rows, height=220) -> QTableWidget:
    tb = QTableWidget(len(rows), len(headers))
    tb.setHorizontalHeaderLabels(headers)
    tb.verticalHeader().setVisible(False)
    tb.setEditTriggers(QAbstractItemView.NoEditTriggers)
    tb.setSelectionBehavior(QAbstractItemView.SelectRows)
    tb.setSelectionMode(QAbstractItemView.SingleSelection)
    tb.setAlternatingRowColors(True)
    for i, r in enumerate(rows):
        for j, v in enumerate(r):
            tb.setItem(i, j, QTableWidgetItem("" if v is None else str(v)))
    tb.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
    tb.horizontalHeader().setStretchLastSection(True)
    tb.setMinimumHeight(height)
    return tb


class SettingsScreen(Screen):
    key = "settings"

    def refresh(self):
        ctx, repo, cfg = self.ctx, self.ctx.repo, self.ctx.cfg
        clear_layout(self.lay)
        head = QHBoxLayout()
        head.addWidget(label(t("set.title"), "h1"))
        head.addStretch(1)
        save = button(t("save"), primary=True)
        save.clicked.connect(self._save)
        head.addWidget(save)
        self.lay.addLayout(head)
        if clear_project.live_warning(cfg):              # TEMPORARY clear-project feature (see README)
            self.lay.addWidget(self._live_warning())

        app = ctx.app
        self.manager = bool(app) and projects.can_manage(app.base, app.appdb, app.person.email)
        if app and cfg.project_id:
            self.lay.addWidget(self._project_card())
        c, cl = card()
        cl.addWidget(label(t("proj.this") + (f": {cfg.project_name}" if cfg.project_name else ""), "h2"))
        form = QFormLayout()
        form.setSpacing(10)
        self.excel = None
        if not cfg.project_id:                               # single-file mode (no projects): old field
            self.excel = QLineEdit(str(cfg.excel_path) if cfg.excel_path else "")
            browse = button(t("set.browse"))
            browse.clicked.connect(self._browse)
            row = QHBoxLayout()
            row.addWidget(self.excel, 1)
            row.addWidget(browse)
            form.addRow(t("set.excel"), row)
            form.addRow("", label(t("set.restart"), "muted"))
        self.fail = QDoubleSpinBox()
        self.fail.setRange(0, 50)
        self.fail.setDecimals(1)
        self.fail.setSuffix(" %")
        self.fail.setValue(cfg.alerts.fail_threshold * 100)
        form.addRow(t("set.fail"), self.fail)
        self.time = QTimeEdit(QTime.fromString(email_time(repo), "HH:mm"))
        self.time.setDisplayFormat("HH:mm")
        sched = button(t("set.apply_sched"))
        sched.clicked.connect(self._schedule)
        row = QHBoxLayout()
        row.addWidget(self.time)
        row.addWidget(sched)
        row.addStretch(1)
        form.addRow(t("set.email_time"), row)
        rt = QLineEdit(t("set.report_note"))
        rt.setReadOnly(True)
        form.addRow(t("set.report_time"), rt)
        self.dry = QCheckBox(t("set.dry"))
        self.dry.setChecked(cfg.alerts.dry_run)
        form.addRow("", self.dry)
        cl.addLayout(form)
        self.lay.addWidget(c)

        c, cl = card()                                       # shared by all projects (Admin / PMO only)
        cl.addWidget(label(t("proj.shared"), "h2"))
        cl.addWidget(label(t("proj.shared_note"), "muted"))
        form = QFormLayout()
        form.setSpacing(10)
        self.pmo = QLineEdit(cfg.alerts.pmo_email)
        form.addRow(t("set.pmo"), self.pmo)
        self.api_key = QLineEdit()                    # Part 6: kept in Windows Credential Manager only
        self.api_key.setEchoMode(QLineEdit.Password)
        self.has_key = bool(weekly_ai.KEYS.get())
        self.api_key.setPlaceholderText(t("set.api_saved") if self.has_key else t("set.api_note"))
        form.addRow(t("set.api_key"), self.api_key)
        self.ai_model = QLineEdit(weekly_ai.model_of(repo, cfg))
        form.addRow(t("set.ai_model"), self.ai_model)
        form.addRow("", label(t("set.ai_policy"), "muted", wrap_text=True))
        cl.addLayout(form)
        for w in (self.pmo, self.api_key, self.ai_model):
            w.setEnabled(self.manager)
        self.lay.addWidget(c)

        if ctx.can(auth.USERS):                  # Part 5: Admin only
            from ..users import users_card
            self.lay.addWidget(users_card(self))

        c, cl = card()
        cl.addWidget(label(t("set.holidays"), "h2"))
        fetches = repo.holiday_fetches(1)
        last = f"{fetches[0]['ts'][:16]} {fetches[0]['result']}" if fetches else t("none")
        cl.addWidget(label(t("set.hol_status", y=", ".join(map(str, sorted(repo.holiday_years()))) or t("none"),
                             f=last), wrap_text=True))
        fb = button(t("set.fetch"))
        fb.clicked.connect(self._fetch)
        fb.setEnabled(self.manager)
        cl.addWidget(fb)
        self.lay.addWidget(c)

        c, cl = card()
        cl.addWidget(label(t("set.backups"), "h2"))
        cl.addWidget(label(t("set.backup_dir", p=cfg.backup_dir), "muted", wrap_text=True))
        self.backups = repo.backups(20)
        self.btable = _table(["#", t("col.date"), "KB", t("col.reason")],
                             [(b["id"], b["ts"][:16].replace("T", " "), b["size_bytes"] // 1024, b["reason"])
                              for b in self.backups], 180)
        cl.addWidget(self.btable)
        rb = button(t("set.restore"))
        rb.clicked.connect(self._restore)
        cl.addWidget(rb)
        self.lay.addWidget(c)

        c, cl = card()
        cl.addWidget(label(t("set.email_log"), "h2"))
        log = repo.email_log(limit=200)
        cl.addWidget(_table([t("col.date"), "Rule", t("col.item"), "To", "Mode", "Result", "Subject"],
                            [(r["ts"][:16].replace("T", " "), r["rule"], r["item_id"] or "", r["to_addr"] or "",
                              r["mode"], r["result"], r["subject"]) for r in log]))
        self.lay.addWidget(c)

        c, cl = card()
        cl.addWidget(label(t("set.templates"), "h2"))
        cl.addWidget(label(t("set.templates_note"), "muted"))
        cl.addWidget(_table(["Rule", "Variant", "Subject"],
                            [(k[0], k[1] or "", v.template) for k, v in SUBJECTS.items()], 260))
        self.lay.addWidget(c)
        if clear_project.enabled(cfg) and clear_project.allowed(repo, ctx.actor):
            self.lay.addWidget(self._danger_zone())
        self.lay.addStretch(1)

    # ------------------------------------------------------------------ multi-project
    def _project_card(self):
        app, cfg = self.ctx.app, self.ctx.cfg
        project = app.appdb.get_project(cfg.project_id)
        c, cl = card()
        cl.addWidget(label(t("proj.card") + f": {project['name']}", "h2"))
        form = QFormLayout()
        form.setSpacing(10)
        row = QHBoxLayout()
        row.addWidget(label(project["excel_path"], wrap_text=True), 1)
        rl = button(t("proj.relink"))
        rl.clicked.connect(self._relink)
        rl.setVisible(self.manager)
        row.addWidget(rl)
        self.relink_link_btn = button(t("proj.relink_link"))
        self.relink_link_btn.clicked.connect(self._relink_link)
        self.relink_link_btn.setVisible(self.manager)
        row.addWidget(self.relink_link_btn)
        form.addRow(t("proj.file"), row)
        self._attachment_row(form, project)
        self.win_from = DatePicker(cfg.window_start.isoformat(), clearable=False)
        self.win_to = DatePicker(cfg.window_end.isoformat(), clearable=False)
        row = QHBoxLayout()
        row.addWidget(self.win_from)
        row.addWidget(label("-"))
        row.addWidget(self.win_to)
        row.addStretch(1)
        form.addRow(t("proj.window"), row)
        form.addRow("", label(t("proj.window_note"), "muted", wrap_text=True))
        cl.addLayout(form)
        if self.manager:
            ab = button(t("proj.archive"))
            ab.clicked.connect(self._archive)
            cl.addWidget(ab)
            arch = [p for p in app.appdb.projects(include_archived=True) if p["archived"]]
            if arch:
                cl.addWidget(label(t("proj.archived"), "h2"))
                self.arch_rows = arch
                self.arch_table = _table([t("proj.name"), t("proj.file")],
                                         [(p["name"], p["excel_path"]) for p in arch], 120)
                cl.addWidget(self.arch_table)
                ub = button(t("proj.unarchive"))
                ub.clicked.connect(self._unarchive)
                from ..projects import DANGER_QSS
                self.del_btn = button(t("proj.delete"))
                self.del_btn.setStyleSheet(DANGER_QSS)
                self.del_btn.clicked.connect(self._delete_archived)
                row = QHBoxLayout()
                row.addWidget(ub)
                row.addWidget(self.del_btn)
                row.addStretch(1)
                cl.addLayout(row)
        return c

    def _attachment_row(self, form: QFormLayout, project: dict) -> None:
        """Result files folder of this project (this PC). Buttons only for an Admin/PMO of this project."""
        cfg = self.ctx.cfg
        chosen = (project.get("attachment_dir") or "").strip()
        url = (project.get("attachment_url") or "").strip() if chosen else ""
        text = url or chosen or t("proj.att_default", p=cfg.local_attachment_dir)
        self.att_label = label(text, wrap_text=True)
        row = QHBoxLayout()
        row.addWidget(self.att_label, 1)
        actor = self.ctx.actor
        if actor is not None and actor.role in projects.MANAGER_ROLES:
            choose = button(t("proj.att_choose"))
            choose.clicked.connect(self._choose_attachment_dir)
            row.addWidget(choose)
            paste = button(t("proj.att_link"))
            paste.clicked.connect(self._paste_attachment_link)
            row.addWidget(paste)
            if chosen:
                reset = button(t("proj.att_reset"))
                reset.clicked.connect(self._reset_attachment_dir)
                row.addWidget(reset)
        form.addRow(t("proj.att_dir"), row)
        if url:
            form.addRow("", label(t("proj.att_link_local", p=chosen), "muted", wrap_text=True))
        form.addRow("", label(t("proj.att_note"), "muted", wrap_text=True))

    def _paste_attachment_link(self) -> None:
        """SharePoint link -> the local folder OneDrive syncs; confirmed and saved like Choose folder."""
        app, cfg = self.ctx.app, self.ctx.cfg
        current = (app.appdb.get_project(cfg.project_id) or {}).get("attachment_url") or ""
        link, ok = QInputDialog.getText(self, t("proj.att_link_title"), t("proj.att_link_prompt"),
                                        QLineEdit.Normal, current)
        if not ok or not link.strip():
            return
        try:
            folder = projects.resolve_attachment_link(app.base, link)
        except projects.AttachmentDirError as exc:
            error(self, t(f"proj.att_{exc.code}", p=exc.path, org=exc.org, orgs=exc.orgs))
            return
        if not confirm(self, t("proj.att_link_q", n=cfg.project_name, u=link.strip(), p=folder)):
            return
        self._save_attachment_dir(None, link=link)

    def _choose_attachment_dir(self) -> None:
        cfg = self.ctx.cfg
        start = str(cfg.attachment_dir if cfg.attachment_dir.is_dir() else "")
        folder = QFileDialog.getExistingDirectory(self, t("proj.att_dir"), start)
        if not folder:
            return
        if not confirm(self, t("proj.att_q", n=cfg.project_name, p=folder)):
            return
        self._save_attachment_dir(folder)

    def _reset_attachment_dir(self) -> None:
        if not confirm(self, t("proj.att_reset_q", n=self.ctx.cfg.project_name)):
            return
        self._save_attachment_dir(None)

    def _save_attachment_dir(self, folder: str | None, link: str | None = None) -> None:
        app, pid = self.ctx.app, self.ctx.cfg.project_id
        try:
            if link:
                projects.set_attachment_link(app.base, app.appdb, app.person, pid, link)
            else:
                projects.set_attachment_dir(app.base, app.appdb, app.person, pid, folder)
        except projects.AttachmentDirError as exc:
            error(self, t(f"proj.att_{exc.code}", p=exc.path, org=exc.org, orgs=exc.orgs))
            return
        except projects.ProjectError as exc:
            error(self, str(exc))
            return
        self.ctx.base_cfg = projects.project_config(app.base, app.appdb.get_project(pid))
        self.ctx.reload_cfg()                             # the next upload uses the new folder, no restart
        info(self, t("proj.att_saved"))
        self.refresh()

    def _relink(self):
        from ..projects import relink_flow
        app = self.ctx.app
        pid = self.ctx.cfg.project_id
        relink_flow(self, app.base, app.appdb, app.person, app.appdb.get_project(pid),
                    on_done=lambda: app.open_project(pid))

    def _relink_link(self) -> None:
        """Relink to a pasted SharePoint .xlsx link (same flow shape as _relink)."""
        from ..projects import relink_link_flow
        app = self.ctx.app
        pid = self.ctx.cfg.project_id
        relink_link_flow(self, app.base, app.appdb, app.person, app.appdb.get_project(pid),
                         on_done=lambda: app.open_project(pid))

    def _archive(self):
        app, cfg = self.ctx.app, self.ctx.cfg
        if not confirm(self, t("proj.archive_q", n=cfg.project_name)):
            return
        try:
            projects.set_archived(app.base, app.appdb, app.person, cfg.project_id, True)
        except projects.ProjectError as exc:
            error(self, str(exc))
            return
        app.open_best()

    def _unarchive(self):
        row = self.arch_table.currentRow()
        if row < 0:
            return
        app = self.ctx.app
        try:
            projects.set_archived(app.base, app.appdb, app.person, self.arch_rows[row]["id"], False)
        except projects.ProjectError as exc:
            error(self, str(exc))
            return
        info(self, t("done"))
        if app.win is not None:
            app.win.retranslate()
        self.ctx.refresh_all()

    def _delete_archived(self) -> None:
        row = self.arch_table.currentRow()
        if row < 0:
            return
        from ..projects import DeleteProjectDialog
        app = self.ctx.app
        if not DeleteProjectDialog(app.base, app.person, self.arch_rows[row], self).exec():
            return
        if app.win is not None:
            app.win.retranslate()
        self.ctx.refresh_all()

    def _live_warning(self):
        lab = label(t("danger.live_warning"), wrap_text=True)
        lab.setObjectName("liveClearWarning")
        lab.setStyleSheet("background:#C62828;color:white;font-weight:bold;padding:10px;border-radius:6px;")
        return lab

    def _danger_zone(self):
        from ..projects import DANGER_QSS, ClearProjectDialog
        c, cl = card()
        c.setStyleSheet("QFrame#card{border:2px solid #C62828;}")
        cl.addWidget(label(t("danger.title"), "h2"))
        cl.addWidget(label(t("danger.note"), "muted", wrap_text=True))
        b = button(t("danger.button"))
        b.setStyleSheet(DANGER_QSS)

        def go():
            if ClearProjectDialog(self.ctx, self).exec():
                if self.ctx.app:
                    self.ctx.app.restart_sync()          # stops the watch: reading Excel is paused
                self.ctx.refresh_all()
        b.clicked.connect(go)
        row = QHBoxLayout()
        row.addWidget(b)
        row.addStretch(1)
        cl.addLayout(row)
        return c

    def _browse(self):
        path, _ = QFileDialog.getOpenFileName(self, t("set.excel"), (str(self.ctx.cfg.excel_path.parent) if self.ctx.cfg.excel_path else ""), "Excel (*.xlsx)")
        if path:
            self.excel.setText(path)

    def _save(self):
        repo, cfg, app = self.ctx.repo, self.ctx.cfg, self.ctx.app
        if cfg.alerts.dry_run and not self.dry.isChecked() and not confirm(self, t("set.dry_off_q")):
            self.dry.setChecked(True)
            return
        excel = self.excel.text().strip() if self.excel is not None else ""
        new_excel = excel if excel and not _same_path(excel, cfg.excel_path) else None
        window_changed = False
        try:
            if app and cfg.project_id:
                import datetime as dt
                ws, we = dt.date.fromisoformat(self.win_from.value()), dt.date.fromisoformat(self.win_to.value())
                if (ws, we) != (cfg.window_start, cfg.window_end):
                    projects.set_window(app.base, app.appdb, app.person, cfg.project_id, ws, we)
                    self.ctx.base_cfg = projects.project_config(app.base, app.appdb.get_project(cfg.project_id))
                    window_changed = True
            save_settings(repo, self.ctx.actor, fail_pct=self.fail.value(), dry_run=self.dry.isChecked(),
                          pmo_email=self.pmo.text() if self.manager else None,
                          email_time=self.time.time().toString("HH:mm"),
                          excel_path=new_excel)
            key = self.api_key.text().strip()
            typed = self.ai_model.text().strip()
            if self.manager and (key or typed != weekly_ai.model_of(repo, cfg)):
                # unchanged model: keep what is stored (blank = follow config [weekly_ai] model)
                model = typed if typed != weekly_ai.model_of(repo, cfg) else (repo.get_setting(weekly_ai.S_MODEL) or "")
                save_ai_settings(repo, self.ctx.actor, model=model, api_key=key or None)
        except (PermissionDenied, projects.ProjectError) as exc:
            error(self, str(exc))
            return
        self.api_key.clear()
        self.ctx.reload_cfg()
        if window_changed:
            return self._reread_after_window()
        if new_excel is not None and self.ctx.restart_own_sync:
            self.ctx.restart_own_sync()                # B2: the sync reads, writes and watches the new file
        info(self, t("set.saved"))
        self.ctx.refresh_all()

    def _reread_after_window(self):
        """The window changed: the sync gets the new window, and the Excel file is read again now (W-6).
        The reread request is stored first, so when the read below can't run (sync busy, paused, file missing)
        the sync / Import from Excel reads the file once with the new window later (T69)."""
        from ...services.importer import reread_editor, request_reread
        from ...services.sync import SyncBusy
        from ..worker import friendly, project_repo, run_in_worker, sync_locked
        app, cfg, editor = self.ctx.app, self.ctx.cfg, self.ctx.editor
        request_reread(self.ctx.repo, cfg, editor)     # before the new SyncThread starts: it may read it first
        app.restart_sync()                             # a new SyncThread with the new window

        def job():
            with project_repo(cfg) as repo, sync_locked(cfg):
                return projects.reread_after_window(cfg, repo, editor)

        def done(_result):
            info(self, t("set.saved"))
            self.ctx.refresh_all()

        def failed(exc):                               # window saved; the stored request reads it later
            if isinstance(exc, SyncBusy):              # the new sync may already have read it (request gone)
                done_already = reread_editor(self.ctx.repo, cfg) is None
                info(self, t("set.saved") if done_already else t("proj.window_reread_later"))
            else:
                error(self, friendly(exc))
            self.ctx.refresh_all()
        return run_in_worker(self, t("proj.window_rereading"), job, done, failed, name="window-reread")

    def _schedule(self):
        try:
            daily, weekly = install_schedule(self.ctx.repo, self.ctx.actor, self.ctx.config_path,
                                             self.time.time().toString("HH:mm"), self.ctx.cfg.project_id,
                                             self.ctx.cfg.project_name or None)
        except (ValueError, PermissionDenied) as exc:
            error(self, str(exc))
            return
        ok = daily.returncode == 0 and weekly.returncode == 0
        msgs = [(p.stdout or p.stderr or "").strip() for p in (daily, weekly)]
        (info if ok else error)(self, "\n".join(m for m in msgs if m))

    def _fetch(self):
        try:
            msgs = fetch_holidays(self.ctx.cfg, self.ctx.repo, self.ctx.actor)
        except PermissionDenied as exc:
            error(self, str(exc))
            return
        info(self, "\n".join(msgs))
        self.refresh()

    def _restore(self):
        row = self.btable.currentRow()
        if row < 0:
            return
        b = self.backups[row]
        if not confirm(self, t("set.restore_q", id=b["id"])):
            return
        from ..worker import project_repo, run_in_worker
        cfg, actor = self.ctx.cfg, self.ctx.actor

        def job():
            with project_repo(cfg) as repo:
                return SyncService(cfg, repo).restore(b["id"], actor)

        def done(_):
            info(self, t("done"))
            self.ctx.refresh_all()
        return run_in_worker(self, t("work.restoring"), job, done, name="restore-backup")
