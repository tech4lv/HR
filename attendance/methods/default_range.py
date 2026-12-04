"""
The date range the monthly summary opens on: this month, last month, or
a month cycle starting on a day the user picks.

Every option spans one full month. A cycle starts on the chosen day and runs for as many days as
that month has, so the dates follow the calendar and are not fixed. The choice is the user's own,
kept in cookies like the last-used view.
"""

import calendar
import datetime

COOKIE = "ms_range"
START_DAY_COOKIE = "ms_range_day"
MONTH, PREVIOUS_MONTH, PAY_PERIOD, CUSTOM = (
    "month",
    "previous_month",
    "pay_period",
    "custom",
)
MODES = (MONTH, PREVIOUS_MONTH, PAY_PERIOD, CUSTOM)
LAST_DAY = 31


def _month(year, month):
    return datetime.date(year, month, 1), datetime.date(
        year, month, calendar.monthrange(year, month)[1]
    )


def user_company(request):
    work_info = getattr(
        getattr(request.user, "employee_get", None), "employee_work_info", None
    )
    return getattr(work_info, "company_id", None)


def parse_start_day(value):
    """A start day, 1 to 31 (31 is the last day of each month), or None."""
    try:
        day = int(value)
    except (TypeError, ValueError):
        return None
    return day if 1 <= day <= LAST_DAY else None


def _ordinal(day):
    if 10 <= day % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
    return f"{day}{suffix}"


def _cycle_start(day, year, month):
    """The day a cycle starts in a given month: the chosen day, or the month's
    last day when the month is too short for it."""
    last = calendar.monthrange(year, month)[1]
    return datetime.date(year, month, min(day, last))


def _cycle(day, today):
    """The ``(from, to)`` cycle containing ``today`` for a start day."""
    start = _cycle_start(day, today.year, today.month)
    if today < start:
        prev_month = today.month - 1 or 12
        prev_year = today.year if today.month > 1 else today.year - 1
        start = _cycle_start(day, prev_year, prev_month)
    # The cycle runs until the day before the next cycle's start.
    next_month = start.month + 1 if start.month < 12 else 1
    next_year = start.year + (1 if start.month == 12 else 0)
    end = _cycle_start(day, next_year, next_month) - datetime.timedelta(days=1)
    return start, end


def range_for(mode, today, company=None, start_day=None):
    """``(from, to)`` for a mode on a day. An unknown mode, or a cycle with no start day, is this month."""
    if mode == PREVIOUS_MONTH:
        last = today.replace(day=1) - datetime.timedelta(days=1)
        return _month(last.year, last.month)
    if mode == CUSTOM and start_day:
        return _cycle(start_day, today)
    # PAY_PERIOD was payroll-driven; without payroll it falls back to this month.
    return _month(today.year, today.month)


def chosen_mode(request):
    mode = request.COOKIES.get(COOKIE)
    return mode if mode in MODES else MONTH


def chosen_start_day(request):
    """The start day the user picked for the cycle option; the 1st until they pick."""
    return parse_start_day(request.COOKIES.get(START_DAY_COOKIE)) or 1


def default_range(request, today=None):
    """The range to open on: the user's choice, this month until they make one."""
    today = today or datetime.date.today()
    return range_for(
        chosen_mode(request), today, user_company(request), chosen_start_day(request)
    )


def rule_text(day):
    """A start day as a rule, not as dates: the dates move with the month."""
    from django.utils.translation import gettext as _

    if day == 1:
        return _("Calendar Month (1st To Last Day)")
    if day == LAST_DAY:
        return _("Cycle Starting On The Last Day Of Each Month")
    return _("Cycle Starting On The %(day)s Of Each Month") % {"day": _ordinal(day)}


def short_month_note(day):
    """What happens in a month too short for the start day (29th to the last day), else empty."""
    from django.utils.translation import gettext as _

    if day == LAST_DAY:
        return _(
            "The Cycle Starts On Whichever Day Ends Each Month: The 28th To The 31st."
        )
    if day > 28:
        return _(
            "A Month With Fewer Than %(day)s Days (February, For Example) Starts On Its Last Day Instead, "
            "And The Cycle Ends The Day Before The Next One Starts."
        ) % {"day": day}
    return ""


def start_day_choices():
    """``(day, label, rule, note)`` for the cycle's start day select."""
    from django.utils.translation import gettext as _

    return [
        (
            day,
            _("Last Day") if day == LAST_DAY else _ordinal(day),
            rule_text(day),
            short_month_note(day),
        )
        for day in range(1, LAST_DAY + 1)
    ]


def choices(request):
    """The options and the rule each follows, for the chooser."""
    from django.utils.translation import gettext as _

    return [
        {"key": MONTH, "label": _("This Month"), "text": rule_text(1)},
        {
            "key": PREVIOUS_MONTH,
            "label": _("Previous Month"),
            "text": _("The Whole Of Last Month"),
        },
        {"key": CUSTOM, "label": _("Month Cycle"), "text": ""},
    ]
