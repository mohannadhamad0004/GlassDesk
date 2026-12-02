"""Pure date/time presentation helpers; never alter the system clock."""
import calendar
from datetime import datetime


def time_text(now, fmt='24', seconds=False):
    if fmt == '12':
        return now.strftime('%I:%M:%S %p' if seconds else '%I:%M %p').lstrip('0')
    return now.strftime('%H:%M:%S' if seconds else '%H:%M')


def date_text(now, fmt='full'):
    if fmt == 'short':
        return now.strftime('%d %b %Y')
    if fmt == 'iso':
        return now.strftime('%Y-%m-%d')
    return now.strftime('%A, %d %B %Y')


def month_shift(year, month, delta):
    index = (year - 1) * 12 + month - 1 + delta
    index = min(9999 * 12 - 1, max(0, index))
    return index // 12 + 1, index % 12 + 1


def month_rows(year, month, sunday=False):
    weeks = calendar.Calendar(firstweekday=6 if sunday else 0).monthdayscalendar(year, month)
    return weeks + [[0] * 7 for _ in range(6-len(weeks))]
