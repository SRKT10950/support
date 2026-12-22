from datetime import date
import calendar
from django.db.models import Count, Q
from django.db.models.functions import TruncMonth, ExtractYear
from django.utils import timezone
from .models import Tracker, TrackerSettings

# The dashboard keeps the original Open/Closed/Rejected grouping; all
# non-terminal workflow stages count towards Open.
OPEN_STATUSES = [value for value in Tracker.Status.values
                 if value not in (Tracker.Status.CLOSED, Tracker.Status.REJECTED)]
COUNTS = {'total':Count('pk'),'open':Count('pk',filter=Q(status__in=OPEN_STATUSES)),
          'closed':Count('pk',filter=Q(status='Closed')),'rejected':Count('pk',filter=Q(status='Rejected'))}

def counts(qs):
    return qs.aggregate(**COUNTS)

def period_filter(qs, params):
    yr, mo = params.get('year',''), params.get('month','')
    year = int(yr) if yr else None
    month = int(mo) if mo else None
    if year is not None and not 1900 <= year <= 9998:
        raise ValueError('Year must be between 1900 and 9998.')
    if month is not None and not 1 <= month <= 12:
        raise ValueError('Month must be between 1 and 12.')
    if year:
        qs=qs.filter(created_date__year=year)
    if month:
        qs=qs.filter(created_date__month=month)
    return qs, year, month

def year_options(qs):
    return sorted(set(qs.order_by().annotate(y=ExtractYear('created_date')).values_list('y',flat=True).distinct()) | {timezone.localdate().year}, reverse=True)

def fy_bounds():
    today=timezone.localdate()
    month=TrackerSettings.current().fiscal_year_start_month
    year=today.year if today.month>=month else today.year-1
    start=date(year,month,1)
    end=date(year+1,month,1)
    return start,end

def report_rows(qs, field, label):
    return [{ 'label':label(row), **{k:row[k] for k in COUNTS}} for row in qs.values(field).annotate(**COUNTS).order_by(field)]

def dashboard_report(qs,params):
    filtered,year,month=period_filter(qs,params)
    today=timezone.localdate()
    yearly=report_rows(filtered.annotate(year=ExtractYear('created_date')),'year',lambda r:str(r['year']))
    monthly=report_rows(filtered.annotate(month=TruncMonth('created_date')),'month',lambda r:r['month'].strftime('%b %Y'))
    departments=report_rows(filtered,'department',lambda r:r['department'])
    developers=[]
    for row in filtered.values('developer__username','developer__first_name','developer__last_name').annotate(**COUNTS).order_by('developer__username'):
        name=' '.join(filter(None,[row['developer__first_name'],row['developer__last_name']]))
        developers.append({'label':f"{name} ({row['developer__username']})" if name else row['developer__username'],**{k:row[k] for k in COUNTS}})
    return {'totals':counts(filtered),'today':counts(qs.filter(created_date=today)),'today_date':today.isoformat(),
            'yearly':yearly,'monthly':monthly,'developers':developers,'departments':departments,
            'year_options':year_options(qs),'selected_year':year,'selected_month':month}

def home_report(qs,params):
    filtered,year,month=period_filter(qs,params)
    start,end=fy_bounds()
    fy=qs.filter(created_date__gte=start,created_date__lt=end)
    return {'totals':counts(filtered),'current_fy':counts(fy),'fy_start':start.isoformat(),
            'fy_end_exclusive':end.isoformat(),'year_options':year_options(qs),'selected_year':year,'selected_month':month}
