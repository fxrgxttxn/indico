# This file is part of Indico.
# Copyright (C) 2002 - 2026 CERN
#
# Indico is free software; you can redistribute it and/or
# modify it under the terms of the MIT License; see the
# LICENSE file for more details.

from datetime import datetime, timedelta

from flask import session
from sqlalchemy.orm import joinedload
from werkzeug.exceptions import NotFound

from indico.core.config import config
from indico.modules.admin.controllers.base import RHAdminBase
from indico.modules.rb.models.reservation_occurrences import ReservationOccurrence
from indico.modules.rb.views import WPRoomBookingUnlinkedBookings
from indico.util.i18n import _


def get_unlinked_occurrences(days=7):
    """Get valid booking occurrences in the next N days not linked to any event."""
    now = datetime.now()
    return (ReservationOccurrence.query
            .filter(ReservationOccurrence.link_id.is_(None),
                    ReservationOccurrence.is_valid,
                    ReservationOccurrence.end_dt > now,
                    ReservationOccurrence.start_dt <= now + timedelta(days=days))
            .options(joinedload('reservation').joinedload('room'))
            .order_by(ReservationOccurrence.start_dt, ReservationOccurrence.reservation_id)
            .all())


class RHUnlinkedBookings(RHAdminBase):
    """List room bookings in the next 7 days not linked to any event."""

    def _check_access(self):
        if not config.ENABLE_ROOMBOOKING:
            raise NotFound(_('The room booking module is not enabled.'))
        RHAdminBase._check_access(self)

    def _process(self):
        occurrences = get_unlinked_occurrences()
        return WPRoomBookingUnlinkedBookings.render_template('unlinked_bookings.html', 'rb_unlinked_bookings',
                                                             occurrences=occurrences, user=session.user)
