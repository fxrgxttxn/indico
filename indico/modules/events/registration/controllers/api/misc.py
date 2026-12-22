# This file is part of Indico.
# Copyright (C) 2002 - 2026 CERN
#
# Indico is free software; you can redistribute it and/or
# modify it under the terms of the MIT License; see the
# LICENSE file for more details.

from operator import itemgetter

from flask import jsonify, session
from marshmallow import fields
from sqlalchemy.orm import joinedload

from indico.core.db import db
from indico.modules.events.controllers.base import RHProtectedEventBase
from indico.modules.events.registration.controllers.management import RHManageRegFormsBase
from indico.modules.events.registration.models.forms import RegistrationForm
from indico.modules.events.sessions.models.blocks import SessionBlock
from indico.modules.events.sessions.models.sessions import Session
from indico.util.date_time import format_interval
from indico.util.iterables import group_list
from indico.web.args import use_kwargs


class RHAPIRegistrationForms(RHProtectedEventBase):
    def _process(self):
        from indico.modules.events.registration.schemas import RegistrationFormPrincipalSchema
        return RegistrationFormPrincipalSchema(many=True).jsonify(self.event.registration_forms)


class RHAPIRegistrationCounts(RHManageRegFormsBase):
    """Return the number of registrations per registration form and state."""

    def _process(self):
        from indico.modules.events.registration.models.registrations import Registration, RegistrationState
        query = (db.session.query(Registration.registration_form_id, Registration.state, db.func.count())
                 .join(RegistrationForm)
                 .filter(RegistrationForm.event_id == self.event.id,
                         ~RegistrationForm.is_deleted,
                         ~Registration.is_deleted)
                 .group_by(Registration.registration_form_id, Registration.state))
        counts = {regform.id: {state.name: 0 for state in RegistrationState} for regform in self.event.registration_forms}
        for regform_id, state, count in query:
            counts.setdefault(regform_id, {})[state.name] = count
        return jsonify({str(regform_id): c for regform_id, c in counts.items()})


class RHAPIEventSessionBlocks(RHProtectedEventBase):
    @use_kwargs({
        'force_event_tz': fields.Boolean(load_default=False),
    }, location='query')
    def _process(self, force_event_tz):
        tzinfo = self.event.tzinfo if force_event_tz else self.event.display_tzinfo
        blocks = (SessionBlock.query
                  .join(Session)
                  .filter(Session.event == self.event,
                          ~Session.is_deleted)
                  .options(joinedload(SessionBlock.timetable_entry).raiseload('*'))
                  .all())
        res = [
            {
                'id': sb.id,
                'start_date': sb.start_dt.astimezone(tzinfo).date().isoformat(),
                'time': format_interval(sb.start_dt.astimezone(tzinfo), sb.end_dt.astimezone(tzinfo), skeleton='Hm'),
                'full_title': sb.full_title,
            }
            for sb in blocks
            if sb.can_access(session.user)
        ]
        return group_list(res, key=itemgetter('start_date'), sort_by=itemgetter('start_date', 'time'))
