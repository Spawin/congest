from datetime import date

from leaves.models import DayPart, LeaveRequest, LeaveType, Status
from leaves.services.calendar import count_half_days


def make_leave(
    requester,
    start: date,
    end: date,
    *,
    status: str = Status.APPROVED,
    leave_type: str = LeaveType.ANNUAL,
    start_part: str = DayPart.MORNING,
    end_part: str = DayPart.AFTERNOON,
) -> LeaveRequest:
    """Crée une demande directement dans un état donné (mise en place de scénarios)."""
    return LeaveRequest.objects.create(
        requester=requester,
        leave_type=leave_type,
        start_date=start,
        start_part=start_part,
        end_date=end,
        end_part=end_part,
        half_days=count_half_days(start, start_part, end, end_part),
        status=status,
    )
